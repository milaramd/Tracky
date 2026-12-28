//! How the app looks: place around the car, glass or solid panels, light or dark.
//! Kept here for the same reason as `shopping_view`.

use axum::{Json, extract::State};
use rusqlite::{Connection, OptionalExtension};
use serde::{Deserialize, Serialize};

use crate::{
    app::Shared,
    db::text_enum,
    error::ApiResult,
    input::{self, Body, Validate},
};

const SETTING: &str = "look";

text_enum!(Mode {
    Auto = "auto",
    Dark = "dark",
    Light = "light",
});

#[derive(Serialize, Deserialize)]
pub struct Look {
    /// Folder in `static/places`, or `studio`. One that is gone falls back to the studio.
    place: String,
    glass: bool,
    /// Transparency of the glass in percent.
    clear: u8,
    mode: Mode,
    /// Damage marks on the model.
    #[serde(default = "yes")]
    marks: bool,
}

fn yes() -> bool {
    true
}

impl Validate for Look {
    fn validate(&mut self) -> Result<(), String> {
        let plain = |c: char| c.is_ascii_lowercase() || c.is_ascii_digit() || c == '-';
        if self.place.is_empty() || self.place.len() > 40 || !self.place.chars().all(plain) {
            return Err("place is not a valid name".into());
        }
        if self.clear > 95 {
            return Err("clear must be 0 to 95".into());
        }
        Ok(())
    }
}

/// `None` until something was chosen: the page knows the defaults.
pub fn load(conn: &Connection) -> rusqlite::Result<Option<Look>> {
    let text: Option<String> = conn
        .query_row(
            "SELECT value FROM settings WHERE key = ?",
            [SETTING],
            |row| row.get(0),
        )
        .optional()?;
    Ok(text.and_then(|text| serde_json::from_str(&text).ok()))
}

pub async fn save(State(app): State<Shared>, Body(body): Body) -> ApiResult<Json<Look>> {
    let look: Look = input::parse(body)?;
    app.db
        .call(move |conn| {
            conn.execute(
                "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                [SETTING, &serde_json::to_string(&look)?],
            )?;
            Ok(Json(look))
        })
        .await
}
