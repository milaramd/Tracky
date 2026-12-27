use axum::{Json, extract::State, http::StatusCode};
use chrono::NaiveDate;
use rusqlite::{Connection, OptionalExtension, Row, named_params, params};
use serde::{Deserialize, Serialize};

use crate::{
    app::Shared,
    car,
    db::{now, text_enum},
    error::{ApiError, ApiResult},
    input::{self, Body, Path, Query, Validate},
    parts::{self, PartStatus},
};

text_enum!(EventKind {
    Replaced = "replaced",
    Inspected = "inspected",
    Ordered = "ordered",
    Note = "note",
});

#[derive(Clone, Serialize, Deserialize)]
pub struct EventData {
    pub part_id: String,
    pub kind: EventKind,
    pub date: NaiveDate,
    pub km: Option<i64>,
    pub cost_cents: Option<i64>,
    pub brand: Option<String>,
    #[serde(rename = "ref")]
    pub reference: Option<String>,
    #[serde(default)]
    pub note: String,
}

#[derive(Clone, Serialize, Deserialize)]
pub struct Event {
    pub id: i64,
    #[serde(flatten)]
    pub data: EventData,
    pub created_at: String,
}

impl Validate for EventData {
    fn validate(&mut self) -> Result<(), String> {
        parts::valid_id(&self.part_id)?;
        input::date("date", self.date)?;
        input::optional_range("km", self.km, input::MAX_KM)?;
        input::optional_range("cost_cents", self.cost_cents, input::MAX_CENTS)?;
        input::optional_text("brand", &mut self.brand, 100)?;
        input::optional_text("ref", &mut self.reference, 100)?;
        input::text("note", &mut self.note, 4000)
    }
}

impl Validate for Event {
    fn validate(&mut self) -> Result<(), String> {
        input::row_id(self.id)?;
        input::required_text("created_at", &mut self.created_at, 40)?;
        self.data.validate()
    }
}

fn from_row(row: &Row) -> rusqlite::Result<Event> {
    Ok(Event {
        id: row.get("id")?,
        data: EventData {
            part_id: row.get("part_id")?,
            kind: row.get("kind")?,
            date: row.get("date")?,
            km: row.get("km")?,
            cost_cents: row.get("cost_cents")?,
            brand: row.get("brand")?,
            reference: row.get("ref")?,
            note: row.get("note")?,
        },
        created_at: row.get("created_at")?,
    })
}

/// Newest first, optionally for one part.
pub fn all(conn: &Connection, part_id: Option<&str>) -> rusqlite::Result<Vec<Event>> {
    conn.prepare(
        "SELECT * FROM events WHERE ?1 IS NULL OR part_id = ?1 ORDER BY date DESC, id DESC",
    )?
    .query_map([part_id], from_row)?
    .collect()
}

fn load(conn: &Connection, id: i64) -> ApiResult<Event> {
    conn.query_row("SELECT * FROM events WHERE id = ?", [id], from_row)
        .optional()?
        .ok_or_else(|| ApiError::not_found("no such event"))
}

/// Inserts, or overwrites the event with the same id.
fn write(
    conn: &Connection,
    id: Option<i64>,
    data: &EventData,
    created_at: &str,
) -> rusqlite::Result<i64> {
    conn.execute(
        "INSERT OR REPLACE INTO events
            (id, part_id, kind, date, km, cost_cents, brand, ref, note, created_at)
         VALUES
            (:id, :part_id, :kind, :date, :km, :cost_cents, :brand, :ref, :note, :created_at)",
        named_params! {
            ":id": id,
            ":part_id": data.part_id,
            ":kind": data.kind,
            ":date": data.date,
            ":km": data.km,
            ":cost_cents": data.cost_cents,
            ":brand": data.brand,
            ":ref": data.reference,
            ":note": data.note,
            ":created_at": created_at,
        },
    )?;
    Ok(conn.last_insert_rowid())
}

pub fn insert(conn: &Connection, data: EventData) -> rusqlite::Result<Event> {
    let created_at = now();
    Ok(Event {
        id: write(conn, None, &data, &created_at)?,
        data,
        created_at,
    })
}

pub fn replaced_on(conn: &Connection, part_id: &str, date: NaiveDate) -> rusqlite::Result<bool> {
    conn.prepare_cached("SELECT 1 FROM events WHERE part_id = ? AND date = ? AND kind = ?")?
        .exists(params![part_id, date, EventKind::Replaced])
}

pub fn store(conn: &Connection, event: &Event) -> rusqlite::Result<()> {
    write(conn, Some(event.id), &event.data, &event.created_at).map(drop)
}

#[derive(Deserialize)]
pub struct Filter {
    part_id: Option<String>,
}

pub async fn list(
    State(app): State<Shared>,
    Query(filter): Query<Filter>,
) -> ApiResult<Json<Vec<Event>>> {
    app.db
        .call(move |conn| Ok(Json(all(conn, filter.part_id.as_deref())?)))
        .await
}

pub async fn create(
    State(app): State<Shared>,
    Body(body): Body,
) -> ApiResult<(StatusCode, Json<Event>)> {
    let data: EventData = input::parse(body)?;
    let shared = app.clone();
    app.db
        .call(move |conn| {
            let tx = conn.transaction()?;
            parts::ensure_exists(&tx, &shared.catalog, &data.part_id)?;
            let event = insert(&tx, data)?;
            let data = &event.data;
            match data.kind {
                EventKind::Replaced => {
                    parts::set_status(&tx, &data.part_id, PartStatus::Replaced)?;
                }
                EventKind::Ordered => {
                    parts::set_status(&tx, &data.part_id, PartStatus::Ordered)?;
                }
                EventKind::Inspected | EventKind::Note => {}
            }
            if let Some(km) = data.km {
                car::raise_km(&tx, km)?;
            }
            tx.commit()?;
            Ok((StatusCode::CREATED, Json(event)))
        })
        .await
}

/// Edits the record only; part status and odometer stay as they are.
pub async fn update(
    State(app): State<Shared>,
    Path(id): Path<i64>,
    Body(patch): Body,
) -> ApiResult<Json<Event>> {
    let shared = app.clone();
    app.db
        .call(move |conn| {
            let tx = conn.transaction()?;
            let mut event = load(&tx, id)?;
            let data = input::merge(&event.data, patch)?;
            if data.part_id != event.data.part_id {
                parts::ensure_exists(&tx, &shared.catalog, &data.part_id)?;
            }
            event.data = data;
            store(&tx, &event)?;
            tx.commit()?;
            Ok(Json(event))
        })
        .await
}

pub async fn delete(State(app): State<Shared>, Path(id): Path<i64>) -> ApiResult<StatusCode> {
    app.db
        .call(move |conn| {
            load(conn, id)?;
            conn.execute("DELETE FROM events WHERE id = ?", [id])?;
            Ok(StatusCode::NO_CONTENT)
        })
        .await
}
