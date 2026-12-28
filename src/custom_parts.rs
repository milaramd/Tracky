use axum::{Json, extract::State, http::StatusCode};
use rusqlite::{Connection, OptionalExtension, Row, named_params, params};
use serde::{Deserialize, Deserializer, Serialize, Serializer, de::Error};

use crate::{
    app::Shared,
    error::{ApiError, ApiResult},
    input::{self, Body, Path, Validate},
    photos::{self, TargetType},
    purchases,
};

const PREFIX: &str = "custom/";

#[derive(Clone, Serialize, Deserialize)]
pub struct CustomPartData {
    pub zone: String,
    pub diagram_id: Option<String>,
    pub name: String,
    pub oem: Option<String>,
    pub qty: Option<i64>,
    pub side: Option<String>,
    #[serde(default)]
    pub notes: String,
}

/// A part missing from the catalogue. Known to the API as `custom/<id>`.
#[derive(Clone, Serialize, Deserialize)]
pub struct CustomPart {
    #[serde(serialize_with = "serialize_id", deserialize_with = "deserialize_id")]
    pub id: i64,
    #[serde(flatten)]
    pub data: CustomPartData,
}

fn part_id(id: i64) -> String {
    format!("{PREFIX}{id}")
}

pub fn parse_id(part_id: &str) -> Option<i64> {
    let id = part_id.strip_prefix(PREFIX)?.parse().ok()?;
    // Only the canonical spelling: ids are compared as text elsewhere.
    (self::part_id(id) == part_id && input::row_id(id).is_ok()).then_some(id)
}

fn serialize_id<S: Serializer>(id: &i64, ser: S) -> Result<S::Ok, S::Error> {
    ser.serialize_str(&part_id(*id))
}

fn deserialize_id<'de, D: Deserializer<'de>>(de: D) -> Result<i64, D::Error> {
    let text = String::deserialize(de)?;
    parse_id(&text).ok_or_else(|| D::Error::custom(format!("invalid custom part id {text:?}")))
}

impl Validate for CustomPartData {
    fn validate(&mut self) -> Result<(), String> {
        input::required_text("zone", &mut self.zone, 64)?;
        input::optional_text("diagram_id", &mut self.diagram_id, 64)?;
        input::required_text("name", &mut self.name, 200)?;
        input::optional_text("oem", &mut self.oem, 64)?;
        input::optional_range("qty", self.qty, 1000)?;
        input::optional_text("side", &mut self.side, 16)?;
        input::text("notes", &mut self.notes, 4000)
    }
}

impl CustomPart {
    pub fn part_id(&self) -> String {
        part_id(self.id)
    }
}

impl Validate for CustomPart {
    fn validate(&mut self) -> Result<(), String> {
        self.data.validate()
    }
}

fn from_row(row: &Row) -> rusqlite::Result<CustomPart> {
    Ok(CustomPart {
        id: row.get("id")?,
        data: CustomPartData {
            zone: row.get("zone")?,
            diagram_id: row.get("diagram_id")?,
            name: row.get("name")?,
            oem: row.get("oem")?,
            qty: row.get("qty")?,
            side: row.get("side")?,
            notes: row.get("notes")?,
        },
    })
}

pub fn all(conn: &Connection) -> rusqlite::Result<Vec<CustomPart>> {
    conn.prepare("SELECT * FROM custom_parts ORDER BY id")?
        .query_map([], from_row)?
        .collect()
}

pub fn exists(conn: &Connection, part_id: &str) -> rusqlite::Result<bool> {
    match parse_id(part_id) {
        Some(id) => conn
            .prepare_cached("SELECT 1 FROM custom_parts WHERE id = ?")?
            .exists([id]),
        None => Ok(false),
    }
}

pub fn zone(conn: &Connection, part_id: &str) -> rusqlite::Result<Option<String>> {
    let Some(id) = parse_id(part_id) else {
        return Ok(None);
    };
    conn.prepare_cached("SELECT zone FROM custom_parts WHERE id = ?")?
        .query_row([id], |row| row.get(0))
        .optional()
}

fn load(conn: &Connection, id: i64) -> ApiResult<CustomPart> {
    conn.query_row("SELECT * FROM custom_parts WHERE id = ?", [id], from_row)
        .optional()?
        .ok_or_else(|| ApiError::not_found("no such custom part"))
}

fn write(conn: &Connection, id: Option<i64>, data: &CustomPartData) -> rusqlite::Result<i64> {
    conn.execute(
        "INSERT OR REPLACE INTO custom_parts
            (id, zone, diagram_id, name, oem, qty, side, notes)
         VALUES (:id, :zone, :diagram_id, :name, :oem, :qty, :side, :notes)",
        named_params! {
            ":id": id,
            ":zone": data.zone,
            ":diagram_id": data.diagram_id,
            ":name": data.name,
            ":oem": data.oem,
            ":qty": data.qty,
            ":side": data.side,
            ":notes": data.notes,
        },
    )?;
    Ok(conn.last_insert_rowid())
}

pub fn insert(conn: &Connection, data: &CustomPartData) -> rusqlite::Result<i64> {
    write(conn, None, data)
}

pub fn restore(conn: &Connection, part: &CustomPart) -> rusqlite::Result<()> {
    write(conn, Some(part.id), &part.data).map(drop)
}

/// The route takes both `custom/12` and plain `12`.
fn id_from_path(path: &str) -> ApiResult<i64> {
    parse_id(path)
        .or_else(|| parse_id(&format!("{PREFIX}{path}")))
        .ok_or_else(|| ApiError::not_found("no such custom part"))
}

pub async fn create(
    State(app): State<Shared>,
    Body(body): Body,
) -> ApiResult<(StatusCode, Json<CustomPart>)> {
    let data: CustomPartData = input::parse(body)?;
    app.db
        .call(move |conn| {
            let id = insert(conn, &data)?;
            Ok((StatusCode::CREATED, Json(CustomPart { id, data })))
        })
        .await
}

pub async fn update(
    State(app): State<Shared>,
    Path(path): Path<String>,
    Body(patch): Body,
) -> ApiResult<Json<CustomPart>> {
    let id = id_from_path(&path)?;
    app.db
        .call(move |conn| {
            let tx = conn.transaction()?;
            let data = input::merge(&load(&tx, id)?.data, patch)?;
            let part = CustomPart { id, data };
            restore(&tx, &part)?;
            tx.commit()?;
            Ok(Json(part))
        })
        .await
}

/// Takes the part's state, events and photos with it. Purchases stay: the money is spent.
pub async fn delete(State(app): State<Shared>, Path(path): Path<String>) -> ApiResult<StatusCode> {
    let id = id_from_path(&path)?;
    let shared = app.clone();
    app.db
        .call(move |conn| {
            let tx = conn.transaction()?;
            let part = load(&tx, id)?;
            let part_id = part.part_id();
            tx.execute("DELETE FROM custom_parts WHERE id = ?", params![id])?;
            tx.execute("DELETE FROM part_states WHERE part_id = ?", [&part_id])?;
            tx.execute("DELETE FROM events WHERE part_id = ?", [&part_id])?;
            purchases::unlink(&tx, &part_id, &part.data.name)?;
            let photos = photos::delete_for_target(&tx, TargetType::Part, &part_id)?;
            tx.commit()?;
            photos::remove_files(&shared.data_dir, &photos);
            Ok(StatusCode::NO_CONTENT)
        })
        .await
}

#[cfg(test)]
mod tests {
    use super::parse_id;

    #[test]
    fn only_canonical_ids() {
        assert_eq!(parse_id("custom/12"), Some(12));
        for bad in [
            "custom/012",
            "custom/+1",
            "custom/0",
            "custom/-1",
            "custom/",
            "12",
        ] {
            assert_eq!(parse_id(bad), None, "{bad}");
        }
    }
}
