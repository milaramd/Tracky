//! Reads spreadsheets saved as CSV: rows and cells, whatever the separator, encoding,
//! header names and number format. Written by hand rather than with a CSV crate to
//! report exact line numbers and quotes that are never closed.

use std::{iter::Peekable, str::Chars};

use chrono::NaiveDate;

use crate::{
    db::text_enum,
    input,
    purchases::{PurchaseKind, PurchaseStatus},
};

const MAX_ROWS: usize = 2000;

text_enum!(Column {
    Id = "id",
    Part = "part",
    PartId = "part_id",
    Oem = "oem",
    Side = "side",
    Kind = "kind",
    Brand = "brand",
    Ref = "ref",
    Shop = "shop",
    Link = "link",
    Qty = "qty",
    UnitPrice = "unit_price",
    Status = "status",
    Date = "date",
    Priority = "priority",
    Category = "category",
    Optional = "optional",
    Choice = "choice",
    Note = "note",
    OldRef = "old_ref",
});

text_enum!(Side {
    Left = "L",
    Right = "R",
});

#[derive(Clone, Copy, PartialEq)]
pub struct RowStatus {
    pub status: PurchaseStatus,
    pub fitted: bool,
}

type Words<T> = &'static [(T, &'static [&'static str])];

#[rustfmt::skip]
const HEADERS: Words<Column> = &[
    (Column::Id, &["id"]),
    (Column::Part, &["part", "partname", "name", "item", "article", "product", "description", "pieza", "nombre",
        "articulo", "producto", "descripcion", "recambio", "repuesto", "concepto"]),
    (Column::PartId, &["partid", "idpieza", "piezaid"]),
    (Column::Oem, &["oem", "oemnumber", "oemno", "oemref", "partnumber", "partno", "bmwnumber", "numerooem",
        "referenciaoem", "refoem", "codigooem", "numerodepieza", "numeropieza"]),
    (Column::Side, &["side", "lado"]),
    (Column::Kind, &["kind", "type", "tipo"]),
    (Column::Brand, &["brand", "make", "manufacturer", "marca", "fabricante"]),
    (Column::Ref, &["ref", "reference", "sku", "referencia", "codigo"]),
    (Column::OldRef, &["oldref", "previousref", "refanterior"]),
    (Column::Shop, &["shop", "store", "seller", "vendor", "supplier", "tienda", "vendedor", "proveedor"]),
    (Column::Link, &["link", "url", "shopurl", "shoplink", "web", "enlace"]),
    (Column::Qty, &["qty", "quantity", "units", "pcs", "cantidad", "cant", "unidades", "uds", "ud"]),
    (Column::UnitPrice, &["unitprice", "price", "priceeach", "priceeur", "unitcost", "cost", "precio", "preciounitario",
        "precioeur", "preciounidad", "coste", "pvp"]),
    (Column::Status, &["status", "state", "estado"]),
    (Column::Date, &["date", "boughton", "purchasedate", "fecha", "fechacompra", "fechadecompra"]),
    (Column::Priority, &["priority", "prioridad"]),
    (Column::Category, &["category", "categoria"]),
    (Column::Optional, &["optional", "nicetohave", "opcional"]),
    (Column::Choice, &["choice", "pickone", "alternative", "eleccion", "alternativa"]),
    (Column::Note, &["note", "notes", "comment", "comments", "nota", "notas", "comentario", "comentarios",
        "observaciones"]),
];

/// A row that fills none of these cannot be told from any other.
const NAMING: [Column; 5] = [
    Column::Id,
    Column::Part,
    Column::PartId,
    Column::Oem,
    Column::Ref,
];

#[rustfmt::skip]
const SIDES: Words<Side> = &[
    (Side::Left, &["l", "left", "lh", "i", "izq", "izquierda", "izquierdo"]),
    (Side::Right, &["r", "right", "rh", "d", "der", "dcha", "dcho", "derecha", "derecho"]),
];

#[rustfmt::skip]
const KINDS: Words<PurchaseKind> = &[
    (PurchaseKind::Part, &["part", "parts", "pieza", "piezas", "recambio", "repuesto"]),
    (PurchaseKind::Fluid, &["fluid", "fluids", "fluido", "fluidos", "liquido", "liquidos"]),
    (PurchaseKind::Labour, &["labour", "labor", "manodeobra"]),
    (PurchaseKind::Shipping, &["shipping", "delivery", "envio", "portes", "gastosdeenvio"]),
    (PurchaseKind::Other, &["other", "otro", "otros", "otra", "otras"]),
];

#[rustfmt::skip]
const STATUSES: Words<RowStatus> = &[
    (RowStatus { status: PurchaseStatus::ToBuy, fitted: false },
        &["tobuy", "buy", "todo", "pending", "pendiente", "comprar", "porcomprar"]),
    (RowStatus { status: PurchaseStatus::Bought, fitted: false },
        &["bought", "purchased", "ordered", "paid", "comprado", "comprada", "pedido", "pedida", "pagado", "pagada"]),
    (RowStatus { status: PurchaseStatus::Bought, fitted: true },
        &["fitted", "installed", "replaced", "montado", "montada", "instalado", "instalada", "cambiado", "cambiada"]),
];

#[rustfmt::skip]
const YES_NO: Words<bool> = &[
    (true, &["yes", "y", "true", "1", "x", "si", "s"]),
    (false, &["no", "n", "false", "0"]),
];

#[rustfmt::skip]
const PRIORITIES: Words<u8> = &[
    (0, &["0", "none", "ninguna"]),
    (1, &["1", "low", "baja"]),
    (2, &["2", "medium", "media"]),
    (3, &["3", "urgent", "high", "urgente", "alta"]),
];

pub struct Table {
    pub delimiter: char,
    pub columns: Vec<Column>,
    pub ignored: Vec<String>,
    pub records: Vec<Record>,
    positions: Vec<(Column, usize)>,
    width: usize,
}

pub struct Record {
    /// Where it starts in the file, from 1.
    pub line: usize,
    cells: Vec<String>,
    stray_text: bool,
}

impl Table {
    pub fn read(bytes: &[u8]) -> Result<Self, String> {
        let text = decode(bytes)?;
        let mut best: Option<Self> = None;
        let mut failure = None;
        for delimiter in [',', ';', '\t'] {
            match Reader::new(&text, delimiter).next() {
                Ok(None) => return Err("the file is empty".into()),
                Ok(Some(header)) => {
                    let table = Self::with_header(delimiter, header.cells);
                    if best
                        .as_ref()
                        .is_none_or(|best| table.columns.len() > best.columns.len())
                    {
                        best = Some(table);
                    }
                }
                Err(message) => failure = Some(message),
            }
        }
        let mut table = match (best, failure) {
            (Some(table), _) if table.columns.iter().any(|c| NAMING.contains(c)) => table,
            (_, Some(message)) => return Err(message),
            _ => {
                return Err("the first line must name the columns, \
                     for example: part, oem, qty, unit_price, link"
                    .into());
            }
        };

        let mut reader = Reader::new(&text, table.delimiter);
        reader.next()?;
        while let Some(record) = reader.next()? {
            if table.records.len() == MAX_ROWS {
                return Err(format!("the file has more than {MAX_ROWS} rows, split it"));
            }
            table.records.push(record);
        }
        Ok(table)
    }

    fn with_header(delimiter: char, header: Vec<String>) -> Self {
        let mut positions: Vec<(Column, usize)> = Vec::new();
        let mut ignored = Vec::new();
        for (at, name) in header.iter().enumerate() {
            match lookup(HEADERS, name) {
                Some(column) if positions.iter().all(|(known, _)| *known != column) => {
                    positions.push((column, at));
                }
                _ if name.is_empty() => {}
                _ => ignored.push(name.clone()),
            }
        }
        Self {
            delimiter,
            columns: positions.iter().map(|(column, _)| *column).collect(),
            ignored,
            records: Vec::new(),
            positions,
            width: header.len(),
        }
    }

    /// The text of a cell, `None` if it is blank or missing.
    pub fn cell<'a>(&self, record: &'a Record, column: Column) -> Option<&'a str> {
        let (_, at) = self.positions.iter().find(|(known, _)| *known == column)?;
        let text = record.cells.get(*at)?;
        (!text.is_empty()).then_some(text)
    }

    /// Signs that the cells of a row are not what they seem.
    pub fn check(&self, record: &Record) -> Result<(), String> {
        if record.stray_text {
            return Err("there is text right after a closing quote".into());
        }
        if record.cells.iter().skip(self.width).any(|c| !c.is_empty()) {
            return Err(format!(
                "the row has more cells than the header: put text that contains \"{}\" in quotes",
                self.delimiter
            ));
        }
        Ok(())
    }
}

struct Reader<'a> {
    chars: Peekable<Chars<'a>>,
    delimiter: char,
    line: usize,
}

impl<'a> Reader<'a> {
    fn new(text: &'a str, delimiter: char) -> Self {
        Self {
            chars: text.chars().peekable(),
            delimiter,
            line: 1,
        }
    }

    /// The next record that is not blank.
    fn next(&mut self) -> Result<Option<Record>, String> {
        while self.chars.peek().is_some() {
            let record = self.record()?;
            if record.cells.iter().any(|cell| !cell.is_empty()) {
                return Ok(Some(record));
            }
        }
        Ok(None)
    }

    fn record(&mut self) -> Result<Record, String> {
        let mut record = Record {
            line: self.line,
            cells: Vec::new(),
            stray_text: false,
        };
        let mut cell = String::new();
        let mut was_quoted = false;
        loop {
            match self.chars.next() {
                None => break,
                Some(c @ ('\n' | '\r')) => {
                    self.end_line(c);
                    break;
                }
                Some(c) if c == self.delimiter => {
                    record.cells.push(cell.trim().to_owned());
                    cell.clear();
                    was_quoted = false;
                }
                Some('"') if !was_quoted && cell.trim().is_empty() => {
                    cell = self.quoted()?;
                    was_quoted = true;
                }
                Some(c) => {
                    record.stray_text |= was_quoted && !c.is_whitespace();
                    cell.push(c);
                }
            }
        }
        record.cells.push(cell.trim().to_owned());
        Ok(record)
    }

    fn quoted(&mut self) -> Result<String, String> {
        let start = self.line;
        let mut text = String::new();
        while let Some(c) = self.chars.next() {
            match c {
                '"' if self.chars.next_if_eq(&'"').is_none() => return Ok(text),
                '\n' | '\r' => {
                    text.push(c);
                    if self.end_line(c) {
                        text.push('\n');
                    }
                }
                _ => text.push(c),
            }
        }
        Err(format!("the quote opened on line {start} is never closed"))
    }

    /// Whether `\r` was followed by `\n`.
    fn end_line(&mut self, c: char) -> bool {
        self.line += 1;
        c == '\r' && self.chars.next_if_eq(&'\n').is_some()
    }
}

fn decode(bytes: &[u8]) -> Result<String, String> {
    if bytes.contains(&0) {
        return Err("this is not a CSV file: save the sheet as CSV (UTF-8)".into());
    }
    let bytes = bytes.strip_prefix(b"\xef\xbb\xbf").unwrap_or(bytes);
    Ok(match str::from_utf8(bytes) {
        Ok(text) => text.to_owned(),
        Err(_) => bytes.iter().map(|byte| windows_1252(*byte)).collect(),
    })
}

fn windows_1252(byte: u8) -> char {
    const HIGH: [char; 32] = [
        '€', '\u{81}', '‚', 'ƒ', '„', '…', '†', '‡', 'ˆ', '‰', 'Š', '‹', 'Œ', '\u{8d}', 'Ž',
        '\u{8f}', '\u{90}', '‘', '’', '“', '”', '•', '–', '—', '˜', '™', 'š', '›', 'œ', '\u{9d}',
        'ž', 'Ÿ',
    ];
    match byte {
        0x80..=0x9f => HIGH[usize::from(byte - 0x80)],
        _ => char::from(byte),
    }
}

/// Case, accents, spaces and punctuation do not count.
fn lookup<T: Copy>(words: Words<T>, text: &str) -> Option<T> {
    let key: String = text
        .chars()
        .flat_map(char::to_lowercase)
        .map(|c| match c {
            'á' | 'à' => 'a',
            'é' | 'è' => 'e',
            'í' | 'ï' => 'i',
            'ó' | 'ò' => 'o',
            'ú' | 'ü' => 'u',
            'ñ' => 'n',
            c => c,
        })
        .filter(|c| c.is_alphanumeric())
        .collect();
    words
        .iter()
        .find(|(_, names)| names.contains(&key.as_str()))
        .map(|(value, _)| *value)
}

pub fn side(text: &str) -> Option<Side> {
    lookup(SIDES, text)
}

pub fn kind(text: &str) -> Result<PurchaseKind, String> {
    lookup(KINDS, text)
        .ok_or_else(|| format!("{text:?} is not one of part, fluid, labour, shipping, other"))
}

pub fn status(text: &str) -> Result<RowStatus, String> {
    lookup(STATUSES, text).ok_or_else(|| format!("{text:?} is not one of to_buy, bought, fitted"))
}

pub fn priority(text: &str) -> Result<u8, String> {
    if text.starts_with('-') {
        return Err(format!("{text:?} is not between 0 and 3"));
    }
    lookup(PRIORITIES, text)
        .ok_or_else(|| format!("{text:?} is not one of none, low, medium, urgent or 0 to 3"))
}

pub fn yes_no(text: &str) -> Result<bool, String> {
    lookup(YES_NO, text).ok_or_else(|| format!("{text:?} is not yes or no"))
}

pub fn id(text: &str) -> Result<i64, String> {
    number(text)
        .filter(|id| input::row_id(*id).is_ok())
        .ok_or_else(|| format!("{text:?} is not a purchase id"))
}

pub fn qty(text: &str) -> Result<i64, String> {
    number(text)
        .filter(|qty| (1..=999).contains(qty))
        .ok_or_else(|| format!("{text:?} is not a whole number from 1 to 999"))
}

/// Day before month, as written in Spain.
pub fn date(text: &str) -> Result<NaiveDate, String> {
    let parts: Vec<&str> = text.split(['-', '/', '.']).map(str::trim).collect();
    let date = match parts[..] {
        [year, month, day] if year.len() == 4 => ymd(year, month, day),
        [day, month, year] if year.len() == 4 => ymd(year, month, day),
        [day, month, year] if year.len() == 2 => ymd(&format!("20{year}"), month, day),
        _ => None,
    };
    date.filter(|date| input::date("date", *date).is_ok())
        .ok_or_else(|| format!("{text:?} is not a date like 2026-01-31 or 31/01/2026"))
}

fn ymd(year: &str, month: &str, day: &str) -> Option<NaiveDate> {
    NaiveDate::from_ymd_opt(
        number(year)?.try_into().ok()?,
        number(month)?.try_into().ok()?,
        number(day)?.try_into().ok()?,
    )
}

/// Digits only: `parse` alone also takes a sign.
fn number(text: &str) -> Option<i64> {
    let digits = text.chars().all(|c| c.is_ascii_digit());
    text.parse().ok().filter(|_| digits)
}

/// Euros to cents. The delimiter hints at the locale of the spreadsheet: `1.234` is
/// 1234 in one that writes `12,50` and therefore separates cells with semicolons.
pub fn price(text: &str, delimiter: char) -> Result<i64, String> {
    let not_a_price = || format!("{text:?} is not a price in euros");
    let lower = text.to_lowercase();
    let mut amount = lower.trim();
    for unit in ["€", "euros", "euro", "eur"] {
        amount = amount.strip_prefix(unit).unwrap_or(amount);
        amount = amount.strip_suffix(unit).unwrap_or(amount).trim();
    }
    if amount.starts_with(['-', '−', '(']) {
        return Err(format!("{text:?} is negative"));
    }

    let is_mark = |c: char| c == '.' || c == ',';
    let (whole, cents) = match amount.rfind(is_mark) {
        None => (amount, ""),
        Some(at) => {
            let (whole, rest) = amount.split_at(at);
            let decimals = &rest[1..];
            let mark = &rest[..1];
            if whole.contains(mark) {
                (amount, "")
            } else if decimals.len() != 3 {
                (whole, decimals)
            } else if whole.contains(is_mark) || delimiter != ';' || whole.starts_with('0') {
                return Err(format!(
                    "{text:?} is ambiguous: write the price with two decimals, like 1234.00"
                ));
            } else {
                (amount, "")
            }
        }
    };
    if amount.ends_with(is_mark) || cents.len() > 2 {
        return Err(not_a_price());
    }
    let cents = match cents.len() {
        0 => 0,
        1 => 10 * number(cents).ok_or_else(not_a_price)?,
        _ => number(cents).ok_or_else(not_a_price)?,
    };
    let euros = grouped(whole).ok_or_else(not_a_price)?;
    if euros.len() > 9 {
        return Err(format!("{text:?} is too much"));
    }
    let total = 100 * number(&euros).ok_or_else(not_a_price)? + cents;
    if total > input::MAX_CENTS {
        return Err(format!("{text:?} is too much"));
    }
    Ok(total)
}

/// The digits of `1234`, `1.234` or `1 234`; one kind of separator, in the right places.
fn grouped(text: &str) -> Option<String> {
    let mut separators = text.chars().filter(|c| !c.is_ascii_digit());
    if let Some(first) = separators.next() {
        let allowed = first == '.' || first == ',' || first.is_whitespace();
        if !allowed || separators.any(|c| c != first) {
            return None;
        }
        let mut groups = text.split(first);
        let head = groups.next()?;
        if !(1..=3).contains(&head.len()) || groups.any(|group| group.len() != 3) {
            return None;
        }
    }
    Some(text.chars().filter(char::is_ascii_digit).collect())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn cells(table: &Table) -> Vec<Vec<&str>> {
        table
            .records
            .iter()
            .map(|record| record.cells.iter().map(String::as_str).collect())
            .collect()
    }

    #[test]
    fn prices() {
        for (text, delimiter, cents) in [
            ("12.5", ',', 1250),
            ("12,50", ',', 1250),
            ("12", ',', 1200),
            ("0", ',', 0),
            ("0,99", ';', 99),
            ("1.234,56", ',', 123_456),
            ("1,234.56", ',', 123_456),
            ("1 234,5", ';', 123_450),
            ("1\u{a0}234,50 €", ';', 123_450),
            ("1.234.567", ',', 123_456_700),
            ("1.234", ';', 123_400),
            ("12,50 €", ',', 1250),
            ("€12.50", ',', 1250),
            ("12.50 EUR", ',', 1250),
            ("10.000.000,00", ';', 1_000_000_000),
        ] {
            assert_eq!(price(text, delimiter), Ok(cents), "{text}");
        }
    }

    #[test]
    fn refused_prices() {
        for (text, delimiter, reason) in [
            ("1.234", ',', "ambiguous"),
            ("1,234", '\t', "ambiguous"),
            ("0.500", ';', "ambiguous"),
            ("-5", ',', "negative"),
            ("€ -5", ',', "negative"),
            ("−5,00", ';', "negative"),
            ("(5)", ',', "negative"),
            ("10000000.01", ',', "too much"),
            ("99999999999999999999999", ',', "too much"),
            ("1.2345", ',', "not a price"),
            ("12.", ',', "not a price"),
            (",", ';', "not a price"),
            ("€", ',', "not a price"),
            ("1.23.45", ',', "not a price"),
            ("1,234.567,89", ';', "not a price"),
            ("12 50", ',', "not a price"),
            ("12€50", ',', "not a price"),
            ("$12", ',', "not a price"),
            ("1e9", ',', "not a price"),
            ("NaN", ',', "not a price"),
            ("٣", ',', "not a price"),
            ("é.é", ',', "not a price"),
            ("ask", ',', "not a price"),
        ] {
            let message = price(text, delimiter).unwrap_err();
            assert!(message.contains(reason), "{message}");
        }
    }

    #[test]
    fn dates() {
        let expected = NaiveDate::from_ymd_opt(2026, 1, 31).unwrap();
        for text in ["2026-01-31", "31/01/2026", "31/1/26", "31.01.2026"] {
            assert_eq!(date(text), Ok(expected), "{text}");
        }
        for text in [
            "2026-02-30",
            "01/31/2026",
            "31/01",
            "31/01/126",
            "0001-01-01",
            "+1/01/2026",
            "ayer",
            "46053",
            "//",
        ] {
            assert!(date(text).is_err(), "{text}");
        }
    }

    #[test]
    fn words() {
        assert_eq!(side("Izquierda"), Some(Side::Left));
        assert_eq!(side("both"), None);
        assert_eq!(kind("Mano de obra"), Ok(PurchaseKind::Labour));
        assert!(status("montado").unwrap().fitted);
        assert_eq!(status("To Buy").unwrap().status, PurchaseStatus::ToBuy);
        assert!(status("maybe").is_err());
        assert_eq!(priority("Urgente"), Ok(3));
        assert_eq!(priority("2"), Ok(2));
        assert!(priority("-1").is_err());
        assert!(priority("4").is_err());
        assert_eq!(yes_no("Sí"), Ok(true));
        assert_eq!(yes_no("NO"), Ok(false));
        assert!(yes_no("maybe").is_err());
        assert_eq!(qty("999"), Ok(999));
        for text in ["0", "1000", "-1", "+1", "1.5", "two"] {
            assert!(qty(text).is_err(), "{text}");
        }
        assert!(id("0").is_err());
    }

    #[test]
    fn every_column_is_recognised_by_its_own_name() {
        for column in Column::ALL {
            assert_eq!(lookup(HEADERS, column.as_str()), Some(*column));
        }
    }

    #[test]
    fn headers() {
        let table = Table::read(
            "\u{feff}Artículo;CANTIDAD; Precio (€) ;Shoe size;;price;Fecha de compra\r\n"
                .as_bytes(),
        )
        .unwrap();
        assert_eq!(table.delimiter, ';');
        let expected = [Column::Part, Column::Qty, Column::UnitPrice, Column::Date];
        assert_eq!(table.columns, expected);
        assert_eq!(
            table.ignored,
            ["Shoe size", "price"],
            "the first price wins"
        );
        assert!(table.records.is_empty());
    }

    #[test]
    fn delimiters_and_encodings() {
        for (text, delimiter) in [
            ("part,unit_price\nOil,10", ','),
            ("part;unit_price\nOil;10", ';'),
            ("part\tunit_price\nOil\t10", '\t'),
            ("part\rOil", ','),
        ] {
            let table = Table::read(text.as_bytes()).unwrap();
            assert_eq!(table.delimiter, delimiter);
            assert_eq!(table.cell(&table.records[0], Column::Part), Some("Oil"));
        }
        let table = Table::read(b"part;precio\nCa\xf1o;5 \x80\n").unwrap();
        assert_eq!(cells(&table), [["Caño", "5 €"]]);
    }

    #[test]
    fn quotes_blank_lines_and_line_numbers() {
        let table = Table::read(
            b"\r\npart,note\r\n\"Bolt, \"\"long\"\"\",\"two\r\nlines\"\r\n\r\n , \r\nPipe 5\",x\r\n\"a\"b,\r\nc,d,e\r\nf,g,,\r\n",
        )
        .unwrap();
        assert_eq!(cells(&table)[0], ["Bolt, \"long\"", "two\r\nlines"]);
        assert_eq!(cells(&table)[1], ["Pipe 5\"", "x"]);
        let lines: Vec<_> = table.records.iter().map(|record| record.line).collect();
        assert_eq!(lines, [3, 7, 8, 9, 10]);
        let sound: Vec<_> = table
            .records
            .iter()
            .map(|record| table.check(record).is_ok())
            .collect();
        assert_eq!(sound, [true, true, false, false, true]);
    }

    #[test]
    fn unusable_files() {
        for (bytes, reason) in [
            (&b""[..], "empty"),
            (b"\xef\xbb\xbf\r\n\r\n", "empty"),
            (b"Oil filter,12.50\nBolt,1\n", "name the columns"),
            (b"qty,price\n1,2\n", "name the columns"),
            (b"part,note\nOil,\"never\nclosed\n", "line 2"),
            (b"\"part", "line 1"),
            (b"PK\x03\x04\x00", "not a CSV"),
        ] {
            let message = Table::read(bytes).err().unwrap();
            assert!(message.contains(reason), "{message}");
        }
    }

    #[test]
    fn row_limit() {
        let rows = |n: usize| format!("part\n{}", "Oil\n\n".repeat(n));
        assert_eq!(
            Table::read(rows(2000).as_bytes()).unwrap().records.len(),
            2000
        );
        assert!(Table::read(rows(2001).as_bytes()).is_err());
    }
}
