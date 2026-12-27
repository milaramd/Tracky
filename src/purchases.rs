use axum::{Json, extract::State, http::StatusCode};
use chrono::{Local, NaiveDate};
use rusqlite::{Connection, OptionalExtension, Row, named_params};
use serde::{Deserialize, Serialize};

use crate::{
    app::Shared,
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
}

#[derive(Clone, Serialize, Deserialize)]
pub struct Purchase {
    pub id: i64,
    #[serde(flatten)]
    pub data: PurchaseData,
    pub created_at: String,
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
        input::text("note", &mut self.note, 4000)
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
             status, bought_on, note, created_at)
         VALUES
            (:id, :part_id, :name, :kind, :brand, :ref, :shop, :url, :qty, :unit_cents,
             :status, :bought_on, :note, :created_at)",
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
pub fn follow(
    conn: &Connection,
    before: Option<&PurchaseData>,
    after: &PurchaseData,
) -> rusqlite::Result<()> {
    let unchanged = before.is_some_and(|b| b.status == after.status && b.part_id == after.part_id);
    let Some(part_id) = after.part_id.as_deref().filter(|_| !unchanged) else {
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

/// For a part about to disappear.
pub fn unlink(conn: &Connection, part_id: &str, part_name: &str) -> rusqlite::Result<()> {
    conn.execute(
        "UPDATE purchases SET part_id = NULL, name = coalesce(name, ?) WHERE part_id = ?",
        [part_name, part_id],
    )
    .map(drop)
}

pub async fn list(State(app): State<Shared>) -> ApiResult<Json<Vec<Purchase>>> {
    app.db.call(|conn| Ok(Json(all(conn)?))).await
}

pub async fn create(
    State(app): State<Shared>,
    Body(body): Body,
) -> ApiResult<(StatusCode, Json<Purchase>)> {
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
            tx.commit()?;
            Ok((StatusCode::CREATED, Json(purchase)))
        })
        .await
}

pub async fn update(
    State(app): State<Shared>,
    Path(id): Path<i64>,
    Body(patch): Body,
) -> ApiResult<Json<Purchase>> {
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
            tx.commit()?;
            Ok(Json(purchase))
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
