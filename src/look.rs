//! How the app looks: place around the car, theme, opacity of the glass.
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

text_enum!(Theme {
    Frost = "frost",
    Liquid = "liquid",
    Dark = "dark",
    Light = "light",
});

#[derive(Serialize, Deserialize)]
pub struct Look {
    /// Folder in `static/places`, or `studio`. One that is gone falls back to the studio.
    place: String,
    /// Missing in what was saved before there were themes: the page then takes it from
    /// `glass`, `mode` and what the phone prefers.
    #[serde(skip_serializing_if = "Option::is_none")]
    theme: Option<Theme>,
    #[serde(skip_serializing_if = "Option::is_none")]
    glass: Option<bool>,
    /// Transparency of the panels in percent.
    clear: u8,
    /// The same for the buttons on the 3D view.
    #[serde(skip_serializing_if = "Option::is_none")]
    clear_buttons: Option<u8>,
    /// Blur behind the panels in px. Missing: what the theme has.
    #[serde(skip_serializing_if = "Option::is_none")]
    blur: Option<u8>,
    /// The same for the buttons.
    #[serde(skip_serializing_if = "Option::is_none")]
    blur_buttons: Option<u8>,
    /// Colour of what is selected, `#rrggbb`. Missing: blue.
    #[serde(skip_serializing_if = "Option::is_none")]
    accent: Option<String>,
    /// Light or dark for the glass themes.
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
        if self.clear.max(self.clear_buttons.unwrap_or(0)) > 100 {
            return Err("clear and clear_buttons must be 0 to 100".into());
        }
        if self.blur.max(self.blur_buttons) > Some(40) {
            return Err("blur and blur_buttons must be 0 to 40".into());
        }
        let hex = |c: &str| {
            c.strip_prefix('#')
                .is_some_and(|c| c.len() == 6 && c.bytes().all(|b| b.is_ascii_hexdigit()))
        };
        if self.accent.as_deref().is_some_and(|c| !hex(c)) {
            return Err("accent must be a colour like #0a84ff".into());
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
