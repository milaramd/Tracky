//! How the shopping list was last filtered and sorted. Kept here because the phone app
//! gets a new port, and with it an empty localStorage, on every start.

use axum::{Json, extract::State};
use rusqlite::{Connection, OptionalExtension};
use serde::{Deserialize, Serialize};

use crate::{
    app::Shared,
    db::text_enum,
    error::ApiResult,
    input::{self, Body, Validate},
};

const SETTING: &str = "shopping_view";

text_enum!(Show {
    All = "all",
    ToBuy = "to_buy",
    Bought = "bought",
});

text_enum!(Sort {
    Priority = "priority",
    Category = "category",
    Price = "price",
    Name = "name",
    Date = "date",
});

#[derive(Serialize, Deserialize)]
#[serde(default)]
pub struct ShoppingView {
    /// Empty means all of them, `""` is what has no category.
    categories: Vec<String>,
    show: Show,
    optional: bool,
    sort: Sort,
}

impl Default for ShoppingView {
    fn default() -> Self {
        Self {
            categories: Vec::new(),
            show: Show::All,
            optional: true,
            sort: Sort::Priority,
        }
    }
}

impl Validate for ShoppingView {
    fn validate(&mut self) -> Result<(), String> {
        if self.categories.len() > 200 {
            return Err("too many categories".into());
        }
        let mut names = self.categories.iter_mut();
        names.try_for_each(|name| input::text("categories", name, 60))
    }
}

/// Something unreadable, from another version, is not worth an error.
pub fn load(conn: &Connection) -> rusqlite::Result<ShoppingView> {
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

pub async fn save(State(app): State<Shared>, Body(body): Body) -> ApiResult<Json<ShoppingView>> {
    let view: ShoppingView = input::parse(body)?;
    app.db
        .call(move |conn| {
            conn.execute(
                "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                [SETTING, &serde_json::to_string(&view)?],
            )?;
            Ok(Json(view))
        })
        .await
}
