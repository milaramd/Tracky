use std::collections::BTreeMap;

use axum::{Json, extract::State};
use rusqlite::{Connection, OptionalExtension, Row, named_params};
use serde::{Deserialize, Serialize};

use crate::{
    app::Shared,
    catalog::Catalog,
    custom_parts,
    db::{now, text_enum},
    error::{ApiError, ApiResult},
    input::{self, Body, Path, Validate},
};

text_enum!(PartStatus {
    None = "none",
    Ok = "ok",
    Watch = "watch",
    Todo = "todo",
    Ordered = "ordered",
    Replaced = "replaced",
});

/// What the owner recorded about a part. Parts without a row have the default state.
#[derive(Clone, Serialize, Deserialize)]
#[serde(default)]
pub struct PartState {
    pub status: PartStatus,
    pub priority: u8,
    pub note: String,
    pub oem_override: Option<String>,
    pub ref_checked: bool,
    pub chosen_brand: Option<String>,
    pub chosen_ref: Option<String>,
    pub updated_at: String,
}

impl Default for PartState {
    fn default() -> Self {
        Self {
            status: PartStatus::None,
            priority: 0,
            note: String::new(),
            oem_override: None,
            ref_checked: false,
            chosen_brand: None,
            chosen_ref: None,
            updated_at: now(),
        }
    }
}

impl Validate for PartState {
    fn validate(&mut self) -> Result<(), String> {
        if self.priority > 3 {
            return Err("priority must be between 0 and 3".into());
        }
        input::text("note", &mut self.note, 4000)?;
        input::optional_text("oem_override", &mut self.oem_override, 64)?;
        input::optional_text("chosen_brand", &mut self.chosen_brand, 100)?;
        input::optional_text("chosen_ref", &mut self.chosen_ref, 100)?;
        input::required_text("updated_at", &mut self.updated_at, 40)
    }
}

pub fn valid_id(part_id: &str) -> Result<(), String> {
    let allowed = |c: char| c.is_alphanumeric() || "-_./".contains(c);
    if (1..=100).contains(&part_id.len()) && part_id.chars().all(allowed) {
        Ok(())
    } else {
        Err(format!("invalid part_id {part_id:?}"))
    }
}

pub fn ensure_exists(conn: &Connection, catalog: &Catalog, part_id: &str) -> ApiResult<()> {
    if catalog.contains(part_id) || custom_parts::exists(conn, part_id)? {
        Ok(())
    } else {
        Err(ApiError::not_found(format!("unknown part {part_id:?}")))
    }
}

fn from_row(row: &Row) -> rusqlite::Result<PartState> {
    Ok(PartState {
        status: row.get("status")?,
        priority: row.get("priority")?,
        note: row.get("note")?,
        oem_override: row.get("oem_override")?,
        ref_checked: row.get("ref_checked")?,
        chosen_brand: row.get("chosen_brand")?,
        chosen_ref: row.get("chosen_ref")?,
        updated_at: row.get("updated_at")?,
    })
}

pub fn all(conn: &Connection) -> rusqlite::Result<BTreeMap<String, PartState>> {
    conn.prepare("SELECT * FROM part_states")?
        .query_map([], |row| Ok((row.get("part_id")?, from_row(row)?)))?
        .collect()
}

pub fn load(conn: &Connection, part_id: &str) -> rusqlite::Result<PartState> {
    let state = conn
        .query_row(
            "SELECT * FROM part_states WHERE part_id = ?",
            [part_id],
            from_row,
        )
        .optional()?;
    Ok(state.unwrap_or_default())
}

pub fn store(conn: &Connection, part_id: &str, state: &PartState) -> rusqlite::Result<()> {
    conn.execute(
        "INSERT OR REPLACE INTO part_states
            (part_id, status, priority, note, oem_override, ref_checked,
             chosen_brand, chosen_ref, updated_at)
         VALUES
            (:part_id, :status, :priority, :note, :oem_override, :ref_checked,
             :chosen_brand, :chosen_ref, :updated_at)",
        named_params! {
            ":part_id": part_id,
            ":status": state.status,
            ":priority": state.priority,
            ":note": state.note,
            ":oem_override": state.oem_override,
            ":ref_checked": state.ref_checked,
            ":chosen_brand": state.chosen_brand,
            ":chosen_ref": state.chosen_ref,
            ":updated_at": state.updated_at,
        },
    )?;
    Ok(())
}

pub fn set_status(conn: &Connection, part_id: &str, status: PartStatus) -> rusqlite::Result<()> {
    let state = PartState {
        status,
        updated_at: now(),
        ..load(conn, part_id)?
    };
    store(conn, part_id, &state)
}

pub async fn update(
    State(app): State<Shared>,
    Path(part_id): Path<String>,
    Body(patch): Body,
) -> ApiResult<Json<PartState>> {
    let shared = app.clone();
    app.db
        .call(move |conn| {
            let tx = conn.transaction()?;
            ensure_exists(&tx, &shared.catalog, &part_id)?;
            let mut state = input::merge(&load(&tx, &part_id)?, patch)?;
            state.updated_at = now();
            store(&tx, &part_id, &state)?;
            tx.commit()?;
            Ok(Json(state))
        })
        .await
}
