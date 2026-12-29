//! How the owner wants the app to behave: what opens first, the 3D view, text and units.
//! Stored like `look`, but with the defaults here: `PUT {}` goes back to them.

use axum::{Json, extract::State};
use rusqlite::{Connection, OptionalExtension};
use serde::{Deserialize, Serialize};

use crate::{
    app::Shared,
    db::text_enum,
    error::ApiResult,
    input::{self, Body, Validate},
};

const SETTING: &str = "prefs";

text_enum!(Tab {
    Work = "work",
    Shopping = "shopping",
    Damage = "damage",
    Catalog = "catalog",
    Car = "car",
});

text_enum!(Layer {
    Body = "body",
    Under = "under",
    Wheels = "wheels",
    Engine = "engine",
    Interior = "interior",
});

text_enum!(Sharpness {
    Saver = "saver",
    Balanced = "balanced",
    Sharp = "sharp",
});

text_enum!(Text {
    Normal = "normal",
    Large = "large",
    Larger = "larger",
});

text_enum!(Distance {
    Km = "km",
    Mi = "mi",
});

/// A key that is missing, in a request or in what an older version stored, gets its default.
#[derive(Serialize, Deserialize)]
#[serde(default)]
pub struct Prefs {
    /// Opened first: the page of the panel and the part of the car.
    tab: Tab,
    layer: Layer,
    /// Status colours on the model at the start.
    status: bool,
    sharpness: Sharpness,
    /// Turning and zooming, in percent.
    speed: u8,
    /// The camera flies to the next view instead of jumping.
    glide: bool,
    /// Name of the part under the mouse.
    names: bool,
    /// The car turns slowly when nobody touches anything.
    turntable: bool,
    text: Text,
    /// Only what is shown and typed: distances are always stored in km.
    distance: Distance,
    /// The screen stays on.
    awake: bool,
}

impl Default for Prefs {
    fn default() -> Self {
        Self {
            tab: Tab::Work,
            layer: Layer::Body,
            status: true,
            sharpness: Sharpness::Balanced,
            speed: 100,
            glide: true,
            names: true,
            turntable: false,
            text: Text::Normal,
            distance: Distance::Km,
            awake: false,
        }
    }
}

impl Validate for Prefs {
    fn validate(&mut self) -> Result<(), String> {
        if !(40..=200).contains(&self.speed) {
            return Err("speed must be 40 to 200".into());
        }
        Ok(())
    }
}

pub fn load(conn: &Connection) -> rusqlite::Result<Prefs> {
    let text: Option<String> = conn
        .query_row(
            "SELECT value FROM settings WHERE key = ?",
            [SETTING],
            |row| row.get(0),
        )
        .optional()?;
    Ok(text
        .and_then(|text| serde_json::from_str(&text).ok())
        .unwrap_or_default())
}

pub async fn save(State(app): State<Shared>, Body(body): Body) -> ApiResult<Json<Prefs>> {
    let prefs: Prefs = input::parse(body)?;
    app.db
        .call(move |conn| {
            conn.execute(
                "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                [SETTING, &serde_json::to_string(&prefs)?],
            )?;
            Ok(Json(prefs))
        })
        .await
}
