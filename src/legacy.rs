//! Seeds and backups from before the purchases ledger keep prices on part states and
//! events. The second migration in db.rs does the same to an existing database.

use serde::Deserialize;

use crate::{
    events::{Event, EventKind},
    input::{self, Validate},
    parts::{PartState, PartStatus},
    purchases::{Purchase, PurchaseData, PurchaseKind, PurchaseStatus},
};

/// What part states used to hold besides the fields of `PartState`.
#[derive(Default, Deserialize)]
#[serde(default)]
pub struct PartPrice {
    shop_url: Option<String>,
    price_cents: Option<i64>,
}

impl Validate for PartPrice {
    fn validate(&mut self) -> Result<(), String> {
        input::optional_url("shop_url", &mut self.shop_url)?;
        input::optional_range("price_cents", self.price_cents, input::MAX_CENTS)
    }
}

/// The price of a part counts only if none of its events has a cost: both record the
/// same money. Its link then goes to the newest of those events.
pub fn purchases(parts: Vec<(String, PartState, PartPrice)>, events: &[Event]) -> Vec<Purchase> {
    let mut found: Vec<_> = events
        .iter()
        .filter(|event| event.data.cost_cents > Some(0))
        .map(|event| (Some(event.id), from_event(event), event.created_at.clone()))
        .collect();

    for (part_id, state, price) in parts {
        let newest = found
            .iter_mut()
            .filter(|(event_id, data, _)| {
                event_id.is_some() && data.part_id.as_ref() == Some(&part_id)
            })
            .max_by_key(|(event_id, data, _)| (data.bought_on, *event_id));
        if let Some((_, data, _)) = newest {
            data.url = price.shop_url;
        } else if price.shop_url.is_some() || price.price_cents.is_some() {
            let updated_at = state.updated_at.clone();
            found.push((None, from_part(part_id, state, price, events), updated_at));
        }
    }

    found.sort_by(|(_, a, a_created), (_, b, b_created)| {
        (a_created, &a.part_id, a.bought_on).cmp(&(b_created, &b.part_id, b.bought_on))
    });
    (1..)
        .zip(found)
        .map(|(id, (_, data, created_at))| Purchase {
            id,
            data,
            created_at,
        })
        .collect()
}

fn from_event(event: &Event) -> PurchaseData {
    let event = &event.data;
    PurchaseData {
        part_id: Some(event.part_id.clone()),
        kind: match event.kind {
            EventKind::Replaced | EventKind::Ordered => PurchaseKind::Part,
            EventKind::Inspected | EventKind::Note => PurchaseKind::Other,
        },
        brand: event.brand.clone(),
        reference: event.reference.clone(),
        unit_cents: event.cost_cents,
        status: PurchaseStatus::Bought,
        bought_on: Some(event.date),
        note: event.note.clone(),
        ..PurchaseData::default()
    }
}

fn from_part(
    part_id: String,
    state: PartState,
    price: PartPrice,
    events: &[Event],
) -> PurchaseData {
    let bought = matches!(state.status, PartStatus::Ordered | PartStatus::Replaced);
    let ordered_on = events
        .iter()
        .map(|event| &event.data)
        .filter(|event| event.kind == EventKind::Ordered && event.part_id == part_id)
        .map(|event| event.date)
        .max();
    PurchaseData {
        part_id: Some(part_id),
        brand: state.chosen_brand,
        reference: state.chosen_ref,
        url: price.shop_url,
        unit_cents: price.price_cents,
        status: if bought {
            PurchaseStatus::Bought
        } else {
            PurchaseStatus::ToBuy
        },
        bought_on: ordered_on.filter(|_| bought),
        ..PurchaseData::default()
    }
}
