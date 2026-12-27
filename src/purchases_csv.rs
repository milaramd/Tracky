use std::collections::{BTreeMap, HashMap, HashSet};

use axum::{
    Json,
    body::Bytes,
    extract::{State, rejection::BytesRejection},
    http::{StatusCode, header},
    response::{IntoResponse, Response},
};
use rusqlite::Connection;
use serde::{Deserialize, Serialize};

use crate::{
    app::Shared,
    db::now,
    error::{ApiError, ApiResult},
    events::{self, EventData, EventKind},
    input::{Query, Validate},
    part_index::{Hit, KnownPart, PartIndex},
    parts::{self, PartState, PartStatus},
    purchases::{self, Purchase, PurchaseData, PurchaseStatus},
    sheet::{self, Column, Record, RowStatus, Side, Table},
};

pub const MAX_FILE: usize = 1024 * 1024;

pub async fn export(State(app): State<Shared>) -> ApiResult<Response> {
    let shared = app.clone();
    let csv = app
        .db
        .call(move |conn| {
            let tx = conn.transaction()?;
            let states = parts::all(&tx)?;
            let index = PartIndex::build(&tx, &shared.catalog, &states)?;
            let mut csv = String::from("\u{feff}");
            write_row(&mut csv, Column::ALL.iter().map(|c| c.as_str().to_owned()));
            for purchase in purchases::all(&tx)? {
                let part_id = purchase.data.part_id.as_deref();
                let part = part_id.and_then(|id| index.by_id(id));
                let priority = part_id
                    .and_then(|id| states.get(id))
                    .map_or(0, |s| s.priority);
                let cells = Column::ALL.iter();
                write_row(
                    &mut csv,
                    cells.map(|column| cell(*column, &purchase, part, priority)),
                );
            }
            Ok(csv)
        })
        .await?;
    let headers = [
        (header::CONTENT_TYPE, "text/csv; charset=utf-8"),
        (
            header::CONTENT_DISPOSITION,
            "attachment; filename=\"e46-shopping.csv\"",
        ),
    ];
    Ok((headers, csv).into_response())
}

fn cell(column: Column, purchase: &Purchase, part: Option<&KnownPart>, priority: u8) -> String {
    let data = &purchase.data;
    let text = |value: &Option<String>| value.clone().unwrap_or_default();
    match column {
        Column::Id => purchase.id.to_string(),
        Column::Part => match (&data.name, part) {
            (Some(name), _) => name.clone(),
            (None, Some(part)) => part.name.clone(),
            (None, None) => String::new(),
        },
        Column::PartId => text(&data.part_id),
        Column::Oem => part.map(|part| text(&part.oem)).unwrap_or_default(),
        Column::Side => part
            .and_then(|part| part.side)
            .map_or("", Side::as_str)
            .to_owned(),
        Column::Kind => data.kind.as_str().to_owned(),
        Column::Brand => text(&data.brand),
        Column::Ref => text(&data.reference),
        Column::Shop => text(&data.shop),
        Column::Link => text(&data.url),
        Column::Qty => data.qty.to_string(),
        Column::UnitPrice => data.unit_cents.map(euros).unwrap_or_default(),
        Column::Status => data.status.as_str().to_owned(),
        Column::Date => data.bought_on.map(|d| d.to_string()).unwrap_or_default(),
        Column::Priority if priority == 0 => String::new(),
        Column::Priority => priority.to_string(),
        Column::Note => data.note.clone(),
    }
}

fn euros(cents: i64) -> String {
    format!("{}.{:02}", cents / 100, cents % 100)
}

fn write_row(csv: &mut String, cells: impl Iterator<Item = String>) {
    for (at, cell) in cells.enumerate() {
        if at > 0 {
            csv.push(',');
        }
        if cell.contains([',', '"', '\n', '\r']) {
            csv.push('"');
            csv.push_str(&cell.replace('"', "\"\""));
            csv.push('"');
        } else {
            csv.push_str(&cell);
        }
    }
    csv.push_str("\r\n");
}

#[derive(Deserialize)]
pub struct Options {
    dry_run: Option<String>,
}

#[derive(Serialize)]
pub struct Report {
    applied: bool,
    columns: Vec<Column>,
    ignored_columns: Vec<String>,
    rows: Vec<RowReport>,
    summary: Summary,
}

#[derive(Clone, Copy, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
enum Action {
    New,
    Update,
    Skip,
}

#[derive(Clone, Copy, Serialize)]
#[serde(rename_all = "snake_case")]
enum MatchedBy {
    PartId,
    Number,
}

#[derive(Serialize)]
struct RowReport {
    line: usize,
    action: Action,
    problems: Vec<String>,
    warnings: Vec<String>,
    purchase: Preview,
    part: Option<PartSummary>,
    matched_by: Option<MatchedBy>,
    /// Of the linked part, once the row is in.
    part_status: Option<PartStatus>,
}

/// A purchase, or for a skipped row as much of it as could be read.
#[derive(Serialize)]
struct Preview {
    id: Option<i64>,
    #[serde(flatten)]
    data: PurchaseData,
    created_at: Option<String>,
}

#[derive(Serialize)]
struct PartSummary {
    id: String,
    name: String,
    side: Option<Side>,
}

#[derive(Default, Serialize)]
struct Summary {
    new: usize,
    update: usize,
    skip: usize,
    to_buy_cents: i64,
    bought_cents: i64,
    unpriced: usize,
}

impl Summary {
    fn add(&mut self, row: &RowReport) {
        match row.action {
            Action::New => self.new += 1,
            Action::Update => self.update += 1,
            Action::Skip => {
                self.skip += 1;
                return;
            }
        }
        let data = &row.purchase.data;
        match (data.unit_cents, data.status) {
            (None, _) => self.unpriced += 1,
            (Some(cents), PurchaseStatus::ToBuy) => self.to_buy_cents += cents * data.qty,
            (Some(cents), PurchaseStatus::Bought) => self.bought_cents += cents * data.qty,
        }
    }
}

/// A dry run does the same work and rolls it back, so its report is exact.
pub async fn import(
    State(app): State<Shared>,
    Query(options): Query<Options>,
    body: Result<Bytes, BytesRejection>,
) -> ApiResult<Json<Report>> {
    let body = body.map_err(|err| match err.status() {
        StatusCode::PAYLOAD_TOO_LARGE => ApiError::too_large("the file is larger than 1 MB"),
        status => ApiError::new(status, err.body_text()),
    })?;
    let dry_run = !matches!(options.dry_run.as_deref(), None | Some("0" | "false"));
    let shared = app.clone();
    app.db
        .call(move |conn| {
            let table = Table::read(&body).map_err(ApiError::bad_request)?;
            let tx = conn.transaction()?;
            let states = parts::all(&tx)?;
            let index = PartIndex::build(&tx, &shared.catalog, &states)?;
            let mut importer = Importer::new(&tx, &table, index, states)?;
            let mut rows = Vec::with_capacity(table.records.len());
            let mut summary = Summary::default();
            for record in &table.records {
                let row = importer.row(record)?;
                summary.add(&row);
                rows.push(row);
            }
            if !dry_run {
                tx.commit()?;
            }
            Ok(Json(Report {
                applied: !dry_run,
                columns: table.columns,
                ignored_columns: table.ignored,
                rows,
                summary,
            }))
        })
        .await
}

/// What makes two rows the same purchase: part or name, ref and shop, in lower case.
type Key = [String; 3];

fn part_key(part_id: &str, reference: Option<&str>, shop: Option<&str>) -> Key {
    key(format!("part {part_id}"), reference, shop)
}

fn name_key(name: &str, reference: Option<&str>, shop: Option<&str>) -> Key {
    key(format!("name {name}"), reference, shop)
}

fn key(subject: String, reference: Option<&str>, shop: Option<&str>) -> Key {
    [&subject, reference.unwrap_or(""), shop.unwrap_or("")].map(str::to_lowercase)
}

struct Importer<'a> {
    conn: &'a Connection,
    table: &'a Table,
    index: PartIndex,
    states: BTreeMap<String, PartState>,
    /// As before the import, by id.
    existing: BTreeMap<i64, Purchase>,
    /// Oldest first.
    by_key: HashMap<Key, Vec<i64>>,
    /// Each purchase answers to one row, so equal rows stay separate purchases.
    taken: HashSet<i64>,
    /// Ids that appear in the file and are therefore not up for a match by key.
    reserved: HashSet<i64>,
}

impl<'a> Importer<'a> {
    fn new(
        conn: &'a Connection,
        table: &'a Table,
        index: PartIndex,
        states: BTreeMap<String, PartState>,
    ) -> ApiResult<Self> {
        let existing: BTreeMap<i64, Purchase> = purchases::all(conn)?
            .into_iter()
            .map(|purchase| (purchase.id, purchase))
            .collect();
        let mut by_key: HashMap<Key, Vec<i64>> = HashMap::new();
        for (id, Purchase { data, .. }) in &existing {
            let (reference, shop) = (data.reference.as_deref(), data.shop.as_deref());
            if let Some(part_id) = &data.part_id {
                let key = part_key(part_id, reference, shop);
                by_key.entry(key).or_default().push(*id);
            }
            if let Some(name) = &data.name {
                let key = name_key(name, reference, shop);
                by_key.entry(key).or_default().push(*id);
            }
        }
        let reserved = table
            .records
            .iter()
            .filter_map(|record| sheet::id(table.cell(record, Column::Id)?).ok())
            .collect();
        Ok(Self {
            conn,
            table,
            index,
            states,
            existing,
            by_key,
            taken: HashSet::new(),
            reserved,
        })
    }

    fn row(&mut self, record: &Record) -> ApiResult<RowReport> {
        let table = self.table;
        let cell = |column| table.cell(record, column);
        let owned = |column| cell(column).map(str::to_owned);
        let mut problems: Vec<String> = table.check(record).err().into_iter().collect();
        let mut warnings = Vec::new();

        let id = parsed(cell(Column::Id), sheet::id, &mut problems);
        let kind = parsed(cell(Column::Kind), sheet::kind, &mut problems);
        let qty = parsed(cell(Column::Qty), sheet::qty, &mut problems);
        let price = |text: &str| sheet::price(text, table.delimiter);
        let unit_cents = parsed(cell(Column::UnitPrice), price, &mut problems);
        let status = parsed(cell(Column::Status), sheet::status, &mut problems);
        let date = parsed(cell(Column::Date), sheet::date, &mut problems);
        let priority = parsed(cell(Column::Priority), sheet::priority, &mut problems);

        let by_id = id.filter(|id| self.existing.contains_key(id));
        if by_id.is_some_and(|id| !self.taken.insert(id)) {
            problems.push("another row has the same id".into());
        }

        let found = self.find_part(record, by_id, &mut warnings);
        let part = found.map(|(at, _)| self.index.part(at));
        let matched_by = found.map(|(_, matched_by)| matched_by);

        // A row without a name still has to be called something if no part gives it one.
        let name = cell(Column::Part);
        let label = name
            .or(cell(Column::Oem))
            .or(cell(Column::Ref))
            .or(cell(Column::PartId));
        // An unlinked purchase has no other place for the OEM number.
        let loose_reference = cell(Column::Ref).or(cell(Column::Oem));
        let matched = by_id.or_else(|| {
            let shop = cell(Column::Shop);
            let part_id = part.map(|part| part.id.as_str());
            let by_part =
                part_id.and_then(|id| self.unclaimed(&part_key(id, cell(Column::Ref), shop)));
            by_part.or_else(|| {
                let id = self.unclaimed(&name_key(label?, loose_reference, shop))?;
                let linked = self.existing[&id].data.part_id.as_deref();
                (linked.is_none() || part_id.is_none() || linked == part_id).then_some(id)
            })
        });
        self.taken.extend(matched);
        let before = matched.map(|id| &self.existing[&id]);

        let mut data = before.map(|b| b.data.clone()).unwrap_or_default();
        if let Some(part) = part {
            data.part_id = Some(part.id.clone());
        }
        // The export fills in the part's own name, which is not worth repeating.
        if name.is_some() && name != part.map(|part| part.name.as_str()) {
            data.name = owned(Column::Part);
        }
        if data.part_id.is_none() {
            data.name = data.name.or(label.map(str::to_owned));
            data.reference = data.reference.or(owned(Column::Oem));
            if cell(Column::Oem).is_some() && cell(Column::Ref).is_some() {
                warnings.push("the OEM number is not kept, there is only room for ref".into());
            }
        }
        data.kind = kind.unwrap_or(data.kind);
        data.brand = owned(Column::Brand).or(data.brand);
        data.reference = owned(Column::Ref).or(data.reference);
        data.shop = owned(Column::Shop).or(data.shop);
        data.url = owned(Column::Link).or(data.url);
        data.qty = qty.unwrap_or(data.qty);
        data.unit_cents = unit_cents.or(data.unit_cents);
        data.note = owned(Column::Note).unwrap_or(data.note);
        if let Some(RowStatus { status, .. }) = status {
            if data.status == PurchaseStatus::Bought && status == PurchaseStatus::ToBuy {
                warnings.push("was bought, goes back to the list of things to buy".into());
            }
            data.status = status;
        }
        if date.is_some() && data.status == PurchaseStatus::ToBuy {
            warnings.push("the date is ignored because the row is not marked as bought".into());
        }
        data.bought_on = date.or(data.bought_on);
        if let Err(message) = data.validate() {
            problems.push(message);
        }
        if let Some(before) = before.filter(|b| by_id.is_some() && !same_subject(&b.data, &data)) {
            warnings.push(format!("replaces {}", self.describe(&before.data)));
        }

        let part = part.or_else(|| self.index.by_id(data.part_id.as_deref()?));
        let mut row = RowReport {
            line: record.line,
            action: Action::Skip,
            problems,
            warnings,
            purchase: Preview {
                id: None,
                data,
                created_at: None,
            },
            part: part.map(|part| PartSummary {
                id: part.id.clone(),
                name: part.name.clone(),
                side: part.side,
            }),
            matched_by,
            part_status: None,
        };
        if !row.problems.is_empty() {
            return Ok(row);
        }

        let data = &row.purchase.data;
        let purchase = match before {
            Some(before) => {
                let purchase = Purchase {
                    data: data.clone(),
                    ..before.clone()
                };
                purchases::store(self.conn, &purchase)?;
                row.action = Action::Update;
                purchase
            }
            None => {
                row.action = Action::New;
                purchases::insert(self.conn, data.clone())?
            }
        };
        let fitted = status.is_some_and(|status| status.fitted);
        if fitted {
            row.warnings
                .extend(self.fit(data, date)?.map(str::to_owned));
        } else {
            purchases::follow(self.conn, before.map(|b| &b.data), data)?;
        }
        match (&data.part_id, priority) {
            (Some(part_id), Some(priority)) => self.set_priority(part_id, priority)?,
            (None, Some(1..)) => row
                .warnings
                .push("the priority is ignored because the row is not linked to a part".into()),
            _ => {}
        }
        if let Some(part_id) = &data.part_id {
            row.part_status = Some(parts::load(self.conn, part_id)?.status);
        }
        row.purchase.id = Some(purchase.id);
        row.purchase.created_at = Some(purchase.created_at);
        Ok(row)
    }

    fn find_part(
        &self,
        record: &Record,
        purchase: Option<i64>,
        warnings: &mut Vec<String>,
    ) -> Option<(usize, MatchedBy)> {
        let cell = |column| self.table.cell(record, column);
        let link = purchase.and_then(|id| self.existing[&id].data.part_id.as_deref());
        if let Some(part_id) = cell(Column::PartId) {
            if let Some(at) = self.index.position(part_id) {
                return Some((at, MatchedBy::PartId));
            }
            if link != Some(part_id) {
                warnings.push(format!("there is no part {part_id:?}"));
            }
        }

        let side = cell(Column::Side).and_then(sheet::side);
        let numbers = [Column::Oem, Column::Ref].map(cell);
        for number in numbers.into_iter().flatten() {
            let mut hits = self.index.by_number(number).to_vec();
            let part = |hit: &Hit| self.index.part(hit.part);
            if side.is_some() {
                prefer(&mut hits, |hit| part(hit).side == side);
            }
            // Before the status: it may have changed since the same row went in.
            prefer(&mut hits, |hit| {
                let id = part(hit).id.as_str();
                let key = part_key(id, cell(Column::Ref), cell(Column::Shop));
                link == Some(id) || (purchase.is_none() && self.unclaimed(&key).is_some())
            });
            prefer(&mut hits, |hit| {
                self.states.get(&part(hit).id).is_some_and(|state| {
                    use PartStatus::{Ordered, Todo, Watch};
                    matches!(state.status, Todo | Ordered | Watch)
                })
            });
            prefer(&mut hits, |hit| hit.exact);
            let Some(hit) = hits.first() else { continue };
            let chosen = part(hit);
            if hits.len() > 1 {
                warnings.push(format!(
                    "{number} fits {} parts, linked to {} ({})",
                    hits.len(),
                    chosen.name,
                    chosen.id
                ));
            } else if side.is_some() && chosen.side.is_some() && chosen.side != side {
                warnings.push(format!("{number} is a part for the other side"));
            }
            return Some((hit.part, MatchedBy::Number));
        }
        if link.is_none()
            && let Some(number) = numbers.into_iter().flatten().next()
        {
            warnings.push(format!("no part has the number {number}, not linked"));
        }
        None
    }

    fn unclaimed(&self, key: &Key) -> Option<i64> {
        let ids = self.by_key.get(key)?.iter();
        ids.copied()
            .find(|id| !self.taken.contains(id) && !self.reserved.contains(id))
    }

    fn fit(
        &self,
        data: &PurchaseData,
        date: Option<chrono::NaiveDate>,
    ) -> ApiResult<Option<&'static str>> {
        let Some(part_id) = &data.part_id else {
            return Ok(Some(
                "not linked to a part, so it is only recorded as bought",
            ));
        };
        if parts::load(self.conn, part_id)?.status != PartStatus::Replaced {
            parts::set_status(self.conn, part_id, PartStatus::Replaced)?;
        }
        let Some(date) = date else {
            return Ok(Some(
                "fitted without a date: the part is set to replaced, but its history gets no entry",
            ));
        };
        if !events::replaced_on(self.conn, part_id, date)? {
            let event = EventData {
                part_id: part_id.clone(),
                kind: EventKind::Replaced,
                date,
                km: None,
                cost_cents: None,
                brand: data.brand.clone(),
                reference: data.reference.clone(),
                note: String::new(),
            };
            events::insert(self.conn, event)?;
        }
        Ok(None)
    }

    fn set_priority(&self, part_id: &str, priority: u8) -> rusqlite::Result<()> {
        let mut state = parts::load(self.conn, part_id)?;
        if state.priority != priority {
            state.priority = priority;
            state.updated_at = now();
            parts::store(self.conn, part_id, &state)?;
        }
        Ok(())
    }

    fn describe(&self, data: &PurchaseData) -> String {
        let part = data.part_id.as_deref();
        let part_name = part.and_then(|id| self.index.by_id(id)).map(|p| &p.name);
        let name = data.name.as_ref().or(part_name).map(String::as_str);
        format!("{:?}", name.or(part).unwrap_or_default())
    }
}

/// The value of a filled cell; one that cannot be read is a problem.
fn parsed<T>(
    cell: Option<&str>,
    parse: impl Fn(&str) -> Result<T, String>,
    problems: &mut Vec<String>,
) -> Option<T> {
    parse(cell?).map_err(|message| problems.push(message)).ok()
}

/// Narrows the choice, unless that would leave nothing.
fn prefer(hits: &mut Vec<Hit>, better: impl Fn(&Hit) -> bool) {
    if hits.iter().any(&better) {
        hits.retain(better);
    }
}

fn same_subject(a: &PurchaseData, b: &PurchaseData) -> bool {
    let same = |a: &Option<String>, b: &Option<String>| match (a, b) {
        (Some(a), Some(b)) => a.to_lowercase() == b.to_lowercase(),
        _ => false,
    };
    same(&a.part_id, &b.part_id) || same(&a.name, &b.name)
}
