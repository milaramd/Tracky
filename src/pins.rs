use axum::{Json, extract::State, http::StatusCode};
use chrono::NaiveDate;
use rusqlite::{Connection, OptionalExtension, Row, named_params};
use serde::{Deserialize, Serialize};

use crate::{
    app::Shared,
    db::{now, text_enum},
    error::{ApiError, ApiResult},
    input::{self, Body, Path, Validate},
    photos::{self, TargetType},
};

text_enum!(PinKind {
    Dent = "dent",
    Scratch = "scratch",
    Rust = "rust",
    Crack = "crack",
    Chip = "chip",
    Leak = "leak",
    Wear = "wear",
    Other = "other",
});

text_enum!(PinStatus {
    Open = "open",
    Fixed = "fixed",
});

#[derive(Clone, Serialize, Deserialize)]
pub struct PinData {
    pub zone: String,
    pub kind: PinKind,
    #[serde(default = "default_severity")]
    pub severity: u8,
    pub pos: [f64; 3],
    pub normal: [f64; 3],
    #[serde(default)]
    pub title: String,
    #[serde(default)]
    pub note: String,
    #[serde(default = "default_status")]
    pub status: PinStatus,
    #[serde(default, deserialize_with = "input::blank_date")]
    pub found_on: Option<NaiveDate>,
    pub size_mm: Option<f64>,
}

fn default_severity() -> u8 {
    1
}

fn default_status() -> PinStatus {
    PinStatus::Open
}

#[derive(Clone, Serialize, Deserialize)]
pub struct Pin {
    pub id: i64,
    #[serde(flatten)]
    pub data: PinData,
    pub created_at: String,
}

impl Validate for PinData {
    fn validate(&mut self) -> Result<(), String> {
        input::required_text("zone", &mut self.zone, 64)?;
        if !(1..=3).contains(&self.severity) {
            return Err("severity must be between 1 and 3".into());
        }
        let in_range = |v: &f64| v.is_finite() && v.abs() <= 1000.0;
        if !self.pos.iter().chain(&self.normal).all(in_range) {
            return Err("pos and normal must be finite and within ±1000".into());
        }
        input::text("title", &mut self.title, 200)?;
        input::text("note", &mut self.note, 4000)?;
        input::optional_date("found_on", self.found_on)?;
        if self
            .size_mm
            .is_some_and(|mm| !(0.0..=10_000.0).contains(&mm))
        {
            return Err("size_mm must be between 0 and 10000".into());
        }
        Ok(())
    }
}

impl Validate for Pin {
    fn validate(&mut self) -> Result<(), String> {
        input::row_id(self.id)?;
        input::required_text("created_at", &mut self.created_at, 40)?;
        self.data.validate()
    }
}

fn from_row(row: &Row) -> rusqlite::Result<Pin> {
    Ok(Pin {
        id: row.get("id")?,
        data: PinData {
            zone: row.get("zone")?,
            kind: row.get("kind")?,
            severity: row.get("severity")?,
            pos: [row.get("px")?, row.get("py")?, row.get("pz")?],
            normal: [row.get("nx")?, row.get("ny")?, row.get("nz")?],
            title: row.get("title")?,
            note: row.get("note")?,
            status: row.get("status")?,
            found_on: row.get("found_on")?,
            size_mm: row.get("size_mm")?,
        },
        created_at: row.get("created_at")?,
    })
}

pub fn all(conn: &Connection) -> rusqlite::Result<Vec<Pin>> {
    conn.prepare("SELECT * FROM pins ORDER BY id")?
        .query_map([], from_row)?
        .collect()
}

fn load(conn: &Connection, id: i64) -> ApiResult<Pin> {
    conn.query_row("SELECT * FROM pins WHERE id = ?", [id], from_row)
        .optional()?
        .ok_or_else(|| ApiError::not_found("no such pin"))
}

pub fn exists(conn: &Connection, id: i64) -> rusqlite::Result<bool> {
    conn.prepare_cached("SELECT 1 FROM pins WHERE id = ?")?
        .exists([id])
}

fn write(
    conn: &Connection,
    id: Option<i64>,
    data: &PinData,
    created_at: &str,
) -> rusqlite::Result<i64> {
    let ([px, py, pz], [nx, ny, nz]) = (data.pos, data.normal);
    conn.execute(
        "INSERT OR REPLACE INTO pins
            (id, zone, kind, severity, px, py, pz, nx, ny, nz,
             title, note, status, found_on, size_mm, created_at)
         VALUES
            (:id, :zone, :kind, :severity, :px, :py, :pz, :nx, :ny, :nz,
             :title, :note, :status, :found_on, :size_mm, :created_at)",
        named_params! {
            ":id": id,
            ":zone": data.zone,
            ":kind": data.kind,
            ":severity": data.severity,
            ":px": px, ":py": py, ":pz": pz,
            ":nx": nx, ":ny": ny, ":nz": nz,
            ":title": data.title,
            ":note": data.note,
            ":status": data.status,
            ":found_on": data.found_on,
            ":size_mm": data.size_mm,
            ":created_at": created_at,
        },
    )?;
    Ok(conn.last_insert_rowid())
}

pub fn insert(conn: &Connection, data: &PinData) -> rusqlite::Result<Pin> {
    let created_at = now();
    Ok(Pin {
        id: write(conn, None, data, &created_at)?,
        data: data.clone(),
        created_at,
    })
}

pub fn store(conn: &Connection, pin: &Pin) -> rusqlite::Result<()> {
    write(conn, Some(pin.id), &pin.data, &pin.created_at).map(drop)
}

pub async fn create(
    State(app): State<Shared>,
    Body(body): Body,
) -> ApiResult<(StatusCode, Json<Pin>)> {
    let data: PinData = input::parse(body)?;
    app.db
        .call(move |conn| Ok((StatusCode::CREATED, Json(insert(conn, &data)?))))
        .await
}

pub async fn update(
    State(app): State<Shared>,
    Path(id): Path<i64>,
    Body(patch): Body,
) -> ApiResult<Json<Pin>> {
    app.db
        .call(move |conn| {
            let tx = conn.transaction()?;
            let mut pin = load(&tx, id)?;
            pin.data = input::merge(&pin.data, patch)?;
            store(&tx, &pin)?;
            tx.commit()?;
            Ok(Json(pin))
        })
        .await
}

/// Takes the pin's photos with it: nothing else would show them any more.
pub async fn delete(State(app): State<Shared>, Path(id): Path<i64>) -> ApiResult<StatusCode> {
    let shared = app.clone();
    app.db
        .call(move |conn| {
            let tx = conn.transaction()?;
            load(&tx, id)?;
            tx.execute("DELETE FROM pins WHERE id = ?", [id])?;
            let photos = photos::delete_for_target(&tx, TargetType::Pin, &id.to_string())?;
            tx.commit()?;
            photos::remove_files(&shared.data_dir, &photos);
            Ok(StatusCode::NO_CONTENT)
        })
        .await
}
