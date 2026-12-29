use std::collections::BTreeMap;

use axum::{Json, extract::State};
use serde::Serialize;

use crate::{
    app::Shared,
    car,
    custom_parts::{self, CustomPart},
    error::ApiResult,
    input::Object,
    look::{self, Look},
    parts::{self, PartState, PartStatus},
    photos::{self, Photo},
    pins::{self, Pin, PinStatus},
    prefs::{self, Prefs},
    purchases::{self, Listed},
    shopping_view::{self, ShoppingView},
    tune,
};

/// Everything the frontend needs besides the catalogue and the event log.
#[derive(Serialize)]
pub struct Overview {
    car: Object,
    parts: BTreeMap<String, PartState>,
    custom_parts: Vec<CustomPart>,
    pins: Vec<Pin>,
    photos: Vec<Photo>,
    purchases: Vec<Listed>,
    /// Shopping category of every part with a state.
    part_categories: BTreeMap<String, String>,
    shopping_view: ShoppingView,
    look: Option<Look>,
    tune: Option<serde_json::Value>,
    prefs: Prefs,
    /// Parts per status, plus `parts`, `pins_open`, `photos` and `events` totals.
    counts: BTreeMap<&'static str, usize>,
    version: &'static str,
}

pub async fn get(State(app): State<Shared>) -> ApiResult<Json<Overview>> {
    let shared = app.clone();
    app.db
        .call(move |conn| {
            // One transaction, so the lists are consistent with each other.
            let tx = conn.transaction()?;
            let parts = parts::all(&tx)?;
            let custom_parts = custom_parts::all(&tx)?;
            let pins = pins::all(&tx)?;
            let photos = photos::all(&tx)?;
            let events: u32 = tx.query_row("SELECT count(*) FROM events", [], |row| row.get(0))?;

            let mut counts: BTreeMap<_, _> = PartStatus::ALL
                .iter()
                .map(|status| (status.as_str(), 0))
                .collect();
            let custom_ids: Vec<String> = custom_parts.iter().map(CustomPart::part_id).collect();
            let known = shared
                .catalog
                .part_ids()
                .chain(custom_ids.iter().map(String::as_str));
            let mut total = 0;
            for part_id in known {
                let status = parts.get(part_id).map_or(PartStatus::None, |s| s.status);
                *counts.entry(status.as_str()).or_default() += 1;
                total += 1;
            }
            let open = |pin: &&Pin| pin.data.status == PinStatus::Open;
            counts.insert("parts", total);
            counts.insert("pins_open", pins.iter().filter(open).count());
            counts.insert("photos", photos.len());
            counts.insert("events", events as usize);

            let mut part_categories = BTreeMap::new();
            for part_id in parts.keys() {
                if let Some(category) = purchases::part_category(&tx, &shared.catalog, part_id)? {
                    part_categories.insert(part_id.clone(), category);
                }
            }

            Ok(Json(Overview {
                car: car::load(&tx)?,
                parts,
                custom_parts,
                pins,
                photos,
                purchases: purchases::listed(&tx, &shared.catalog)?,
                part_categories,
                shopping_view: shopping_view::load(&tx)?,
                look: look::load(&tx)?,
                tune: tune::load(&tx)?,
                prefs: prefs::load(&tx)?,
                counts,
                version: env!("CARGO_PKG_VERSION"),
            }))
        })
        .await
}
