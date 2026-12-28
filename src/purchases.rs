use std::collections::HashMap;

use axum::{Json, extract::State, http::StatusCode};
use chrono::{DateTime, Local, NaiveDate};
use rusqlite::{Connection, OptionalExtension, Row, named_params};
use serde::{Deserialize, Serialize};

use crate::{
    app::Shared,
    catalog::Catalog,
    custom_parts,
    db::{now, text_enum},
    error::{ApiError, ApiResult},
    input::{self, Body, Path, Validate},
    parts::{self, PartStatus},
};

text_enum!(PurchaseKind {
    Part = "part",
    Fluid = "fluid",
    Labour = "labour",
    Shipping = "shipping",
    Other = "other",
});

text_enum!(PurchaseStatus {
    ToBuy = "to_buy",
    Bought = "bought",
});

// Of purchases with the same `choice` only one is needed. The cheapest counts for all of
// them in the totals, until one is bought and the rest is not needed any more.
text_enum!(Pick {
    Counted = "counted",
    Other = "other",
    NotNeeded = "not_needed",
});

#[derive(Clone, Serialize, Deserialize)]
#[serde(default)]
pub struct PurchaseData {
    pub part_id: Option<String>,
    pub name: Option<String>,
    pub kind: PurchaseKind,
    pub brand: Option<String>,
    #[serde(rename = "ref")]
    pub reference: Option<String>,
    pub shop: Option<String>,
    pub url: Option<String>,
    pub qty: i64,
    pub unit_cents: Option<i64>,
    pub status: PurchaseStatus,
    /// `None` on something bought means the date is not known.
    #[serde(deserialize_with = "input::blank_date")]
    pub bought_on: Option<NaiveDate>,
    pub note: String,
    /// `None` leaves it to `default_category`.
    pub category: Option<String>,
    /// Nice to have: counted apart, and no reason to put its part on the work list.
    pub optional: bool,
    /// Purchases with the same text are alternatives.
    pub choice: Option<String>,
}

#[derive(Clone, Serialize, Deserialize)]
pub struct Purchase {
    pub id: i64,
    #[serde(flatten)]
    pub data: PurchaseData,
    pub created_at: String,
}

/// A purchase with what the catalogue and the other purchases say about it.
#[derive(Clone, Serialize)]
pub struct Listed {
    #[serde(flatten)]
    pub purchase: Purchase,
    pub default_category: Option<String>,
    /// `None` without alternatives and for what has been bought.
    pub pick: Option<Pick>,
}

/// Money and how many prices are missing, with alternatives counted once.
#[derive(Default, Serialize)]
pub struct Totals {
    to_buy_cents: i64,
    optional_cents: i64,
    bought_cents: i64,
    unpriced: usize,
}

impl Totals {
    pub fn add(&mut self, data: &PurchaseData, pick: Option<Pick>) {
        if matches!(pick, Some(Pick::Other | Pick::NotNeeded)) {
            return;
        }
        let Some(cents) = data.total() else {
            self.unpriced += 1;
            return;
        };
        match (data.status, data.optional) {
            (PurchaseStatus::Bought, _) => self.bought_cents += cents,
            (PurchaseStatus::ToBuy, true) => self.optional_cents += cents,
            (PurchaseStatus::ToBuy, false) => self.to_buy_cents += cents,
        }
    }
}

impl PurchaseData {
    fn total(&self) -> Option<i64> {
        self.unit_cents.map(|cents| cents * self.qty)
    }

    fn wish(&self) -> bool {
        self.optional && self.status == PurchaseStatus::ToBuy
    }
}

impl Default for PurchaseData {
    fn default() -> Self {
        Self {
            part_id: None,
            name: None,
            kind: PurchaseKind::Part,
            brand: None,
            reference: None,
            shop: None,
            url: None,
            qty: 1,
            unit_cents: None,
            status: PurchaseStatus::ToBuy,
            bought_on: None,
            note: String::new(),
            category: None,
            optional: false,
            choice: None,
        }
    }
}

impl Validate for PurchaseData {
    fn validate(&mut self) -> Result<(), String> {
        input::optional_text("part_id", &mut self.part_id, 100)?;
        if let Some(part_id) = &self.part_id {
            parts::valid_id(part_id)?;
        }
        input::optional_text("name", &mut self.name, 200)?;
        if self.part_id.is_none() && self.name.is_none() {
            return Err("a purchase needs a name or a part".into());
        }
        input::optional_text("brand", &mut self.brand, 100)?;
        input::optional_text("ref", &mut self.reference, 100)?;
        input::optional_text("shop", &mut self.shop, 100)?;
        input::optional_url("url", &mut self.url)?;
        if !(1..=999).contains(&self.qty) {
            return Err("qty must be between 1 and 999".into());
        }
        input::optional_range("unit_cents", self.unit_cents, input::MAX_CENTS)?;
        if self.status == PurchaseStatus::ToBuy {
            self.bought_on = None;
        }
        input::optional_date("bought_on", self.bought_on)?;
        input::text("note", &mut self.note, 4000)?;
        input::optional_text("category", &mut self.category, 60)?;
        input::optional_text("choice", &mut self.choice, 100)
    }
}

impl Validate for Purchase {
    fn validate(&mut self) -> Result<(), String> {
        input::row_id(self.id)?;
        input::required_text("created_at", &mut self.created_at, 40)?;
        self.data.validate()
    }
}

fn from_row(row: &Row) -> rusqlite::Result<Purchase> {
    Ok(Purchase {
        id: row.get("id")?,
        data: PurchaseData {
            part_id: row.get("part_id")?,
            name: row.get("name")?,
            kind: row.get("kind")?,
            brand: row.get("brand")?,
            reference: row.get("ref")?,
            shop: row.get("shop")?,
            url: row.get("url")?,
            qty: row.get("qty")?,
            unit_cents: row.get("unit_cents")?,
            status: row.get("status")?,
            bought_on: row.get("bought_on")?,
            note: row.get("note")?,
            category: row.get("category")?,
            optional: row.get("optional")?,
            choice: row.get("choice")?,
        },
        created_at: row.get("created_at")?,
    })
}

/// Newest first.
pub fn all(conn: &Connection) -> rusqlite::Result<Vec<Purchase>> {
    conn.prepare("SELECT * FROM purchases ORDER BY created_at DESC, id DESC")?
        .query_map([], from_row)?
        .collect()
}

pub fn listed(conn: &Connection, catalog: &Catalog) -> rusqlite::Result<Vec<Listed>> {
    let purchases = all(conn)?;
    let picks = picks(&purchases);
    purchases
        .into_iter()
        .map(|purchase| {
            Ok(Listed {
                default_category: default_category(conn, catalog, &purchase.data)?,
                pick: picks.get(&purchase.id).copied(),
                purchase,
            })
        })
        .collect()
}

fn listed_one(conn: &Connection, catalog: &Catalog, id: i64) -> ApiResult<Listed> {
    let mut list = listed(conn, catalog)?.into_iter();
    list.find(|listed| listed.purchase.id == id)
        .ok_or_else(|| ApiError::not_found("no such purchase"))
}

pub fn default_category(
    conn: &Connection,
    catalog: &Catalog,
    data: &PurchaseData,
) -> rusqlite::Result<Option<String>> {
    if let Some(part_id) = &data.part_id
        && let Some(category) = part_category(conn, catalog, part_id)?
    {
        return Ok(Some(category));
    }
    let category = match data.kind {
        PurchaseKind::Fluid | PurchaseKind::Labour => Some("Service"),
        PurchaseKind::Shipping => Some("Shipping"),
        PurchaseKind::Part | PurchaseKind::Other => None,
    };
    Ok(category.map(str::to_owned))
}

/// Custom parts belong with the catalogue parts of their zone.
pub fn part_category(
    conn: &Connection,
    catalog: &Catalog,
    part_id: &str,
) -> rusqlite::Result<Option<String>> {
    let category = match catalog.shopping_category(part_id) {
        Some(category) => Some(category),
        None => custom_parts::zone(conn, part_id)?
            .and_then(|zone| catalog.shopping_category_of_zone(&zone)),
    };
    Ok(category.map(str::to_owned))
}

fn picks(purchases: &[Purchase]) -> HashMap<i64, Pick> {
    let mut groups: HashMap<String, Vec<&Purchase>> = HashMap::new();
    for purchase in purchases {
        if let Some(choice) = &purchase.data.choice {
            let group = groups.entry(choice.to_lowercase()).or_default();
            group.push(purchase);
        }
    }
    let mut picks = HashMap::new();
    for group in groups.values() {
        let (open, bought): (Vec<&Purchase>, Vec<_>) = group
            .iter()
            .copied()
            .partition(|purchase| purchase.data.status == PurchaseStatus::ToBuy);
        let cheapest = open
            .iter()
            .min_by_key(|purchase| {
                let total = purchase.data.total();
                (total.is_none(), total, purchase.id)
            })
            .map(|purchase| purchase.id);
        for purchase in open {
            let pick = if !bought.is_empty() {
                Pick::NotNeeded
            } else if cheapest == Some(purchase.id) {
                Pick::Counted
            } else {
                Pick::Other
            };
            picks.insert(purchase.id, pick);
        }
    }
    picks
}

fn load(conn: &Connection, id: i64) -> ApiResult<Purchase> {
    conn.query_row("SELECT * FROM purchases WHERE id = ?", [id], from_row)
        .optional()?
        .ok_or_else(|| ApiError::not_found("no such purchase"))
}

fn write(
    conn: &Connection,
    id: Option<i64>,
    data: &PurchaseData,
    created_at: &str,
) -> rusqlite::Result<i64> {
    conn.execute(
        "INSERT OR REPLACE INTO purchases
            (id, part_id, name, kind, brand, ref, shop, url, qty, unit_cents,
             status, bought_on, note, category, optional, choice, created_at)
         VALUES
            (:id, :part_id, :name, :kind, :brand, :ref, :shop, :url, :qty, :unit_cents,
             :status, :bought_on, :note, :category, :optional, :choice, :created_at)",
        named_params! {
            ":id": id,
            ":part_id": data.part_id,
            ":name": data.name,
            ":kind": data.kind,
            ":brand": data.brand,
            ":ref": data.reference,
            ":shop": data.shop,
            ":url": data.url,
            ":qty": data.qty,
            ":unit_cents": data.unit_cents,
            ":status": data.status,
            ":bought_on": data.bought_on,
            ":note": data.note,
            ":category": data.category,
            ":optional": data.optional,
            ":choice": data.choice,
            ":created_at": created_at,
        },
    )?;
    Ok(conn.last_insert_rowid())
}

pub fn insert(conn: &Connection, data: PurchaseData) -> rusqlite::Result<Purchase> {
    let created_at = now();
    Ok(Purchase {
        id: write(conn, None, &data, &created_at)?,
        data,
        created_at,
    })
}

pub fn store(conn: &Connection, purchase: &Purchase) -> rusqlite::Result<()> {
    write(
        conn,
        Some(purchase.id),
        &purchase.data,
        &purchase.created_at,
    )
    .map(drop)
}

/// Moves the linked part along when a purchase is new or changed status or part.
/// A wish does so once it is bought or no longer optional.
pub fn follow(
    conn: &Connection,
    before: Option<&PurchaseData>,
    after: &PurchaseData,
) -> rusqlite::Result<()> {
    let unchanged = before.is_some_and(|b| {
        b.status == after.status && b.part_id == after.part_id && b.wish() == after.wish()
    });
    let moves = !unchanged && !after.wish();
    let Some(part_id) = after.part_id.as_deref().filter(|_| moves) else {
        return Ok(());
    };
    use PartStatus::{None, Ok as Fine, Ordered, Todo, Watch};
    match (after.status, parts::load(conn, part_id)?.status) {
        (PurchaseStatus::ToBuy, None | Fine | Watch) => parts::set_status(conn, part_id, Todo),
        (PurchaseStatus::Bought, None | Fine | Watch | Todo) => {
            parts::set_status(conn, part_id, Ordered)
        }
        _ => Ok(()),
    }
}

/// A purchase that turns into a wish takes its part off the work list again, if it was
/// the purchase that put it there and nothing was added since.
pub fn release(conn: &Connection, before: &Purchase, after: &PurchaseData) -> ApiResult<()> {
    let data = &before.data;
    let same_part = data.part_id == after.part_id || data.part_id.is_none();
    let Some(part_id) = after.part_id.as_deref().filter(|_| same_part) else {
        return Ok(());
    };
    if data.status != PurchaseStatus::ToBuy || data.optional || !after.wish() {
        return Ok(());
    }
    let state = parts::load(conn, part_id)?;
    let untouched = state.priority == 0 && state.note.is_empty();
    if state.status == PartStatus::Todo
        && untouched
        && together(&state.updated_at, &before.created_at)
    {
        parts::set_status(conn, part_id, PartStatus::None)?;
    }
    Ok(())
}

/// Within the few seconds that an import may take.
fn together(a: &str, b: &str) -> bool {
    let time = |text| DateTime::parse_from_rfc3339(text).ok();
    match (time(a), time(b)) {
        (Some(a), Some(b)) => (a - b).num_seconds().abs() <= 3,
        _ => false,
    }
}

/// For a part about to disappear.
pub fn unlink(conn: &Connection, part_id: &str, part_name: &str) -> rusqlite::Result<()> {
    conn.execute(
        "UPDATE purchases SET part_id = NULL, name = coalesce(name, ?) WHERE part_id = ?",
        [part_name, part_id],
    )
    .map(drop)
}

pub async fn list(State(app): State<Shared>) -> ApiResult<Json<Vec<Listed>>> {
    let shared = app.clone();
    app.db
        .call(move |conn| {
            let tx = conn.transaction()?;
            Ok(Json(listed(&tx, &shared.catalog)?))
        })
        .await
}

pub async fn create(
    State(app): State<Shared>,
    Body(body): Body,
) -> ApiResult<(StatusCode, Json<Listed>)> {
    let dated = body.contains_key("bought_on");
    let mut data: PurchaseData = input::parse(body)?;
    if data.status == PurchaseStatus::Bought && !dated {
        data.bought_on = Some(Local::now().date_naive());
    }
    let shared = app.clone();
    app.db
        .call(move |conn| {
            let tx = conn.transaction()?;
            if let Some(part_id) = &data.part_id {
                parts::ensure_exists(&tx, &shared.catalog, part_id)?;
            }
            let purchase = insert(&tx, data)?;
            follow(&tx, None, &purchase.data)?;
            let listed = listed_one(&tx, &shared.catalog, purchase.id)?;
            tx.commit()?;
            Ok((StatusCode::CREATED, Json(listed)))
        })
        .await
}

pub async fn update(
    State(app): State<Shared>,
    Path(id): Path<i64>,
    Body(patch): Body,
) -> ApiResult<Json<Listed>> {
    let dated = patch.contains_key("bought_on");
    let shared = app.clone();
    app.db
        .call(move |conn| {
            let tx = conn.transaction()?;
            let before = load(&tx, id)?;
            let mut data: PurchaseData = input::merge(&before.data, patch)?;
            if data.status == PurchaseStatus::Bought && data.status != before.data.status && !dated
            {
                data.bought_on = Some(Local::now().date_naive());
            }
            if let Some(part_id) = &data.part_id
                && data.part_id != before.data.part_id
            {
                parts::ensure_exists(&tx, &shared.catalog, part_id)?;
            }
            let purchase = Purchase {
                data,
                ..before.clone()
            };
            store(&tx, &purchase)?;
            follow(&tx, Some(&before.data), &purchase.data)?;
            release(&tx, &before, &purchase.data)?;
            let listed = listed_one(&tx, &shared.catalog, id)?;
            tx.commit()?;
            Ok(Json(listed))
        })
        .await
}

pub async fn delete(State(app): State<Shared>, Path(id): Path<i64>) -> ApiResult<StatusCode> {
    app.db
        .call(move |conn| {
            load(conn, id)?;
            conn.execute("DELETE FROM purchases WHERE id = ?", [id])?;
            Ok(StatusCode::NO_CONTENT)
        })
        .await
}
