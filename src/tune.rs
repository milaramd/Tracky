//! What the owner tried on: the version on the model and the saved ones. The page alone knows
//! what the keys mean, so it is kept as it comes. Stored like `look`.

use axum::{Json, extract::State};
use rusqlite::{Connection, OptionalExtension};
use serde_json::{Map, Value};

use crate::{
    app::Shared,
    error::ApiResult,
    input::{self, Body, Validate},
};

const SETTING: &str = "tune";

#[derive(serde::Deserialize)]
#[serde(transparent)]
pub struct Tune(Map<String, Value>);

impl Validate for Tune {
    fn validate(&mut self) -> Result<(), String> {
        if self.0.keys().any(|key| key != "now" && key != "saved") {
            return Err("only now and saved are kept".into());
        }
        Ok(())
    }
}

pub fn load(conn: &Connection) -> rusqlite::Result<Option<Value>> {
    let text: Option<String> = conn
        .query_row(
            "SELECT value FROM settings WHERE key = ?",
            [SETTING],
            |row| row.get(0),
        )
        .optional()?;
    Ok(text.and_then(|text| serde_json::from_str(&text).ok()))
}

pub async fn save(State(app): State<Shared>, Body(body): Body) -> ApiResult<Json<Value>> {
    let Tune(tune) = input::parse(body)?;
    app.db
        .call(move |conn| {
            let tune = Value::Object(tune);
            conn.execute(
                "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                [SETTING, &tune.to_string()],
            )?;
            Ok(Json(tune))
        })
        .await
}
