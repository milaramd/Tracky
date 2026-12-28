//! Finds parts by id or by any number they are sold under.

use std::collections::{BTreeMap, HashMap};

use rusqlite::Connection;

use crate::{
    catalog::Catalog,
    custom_parts,
    parts::PartState,
    sheet::{self, Side},
};

pub struct KnownPart {
    pub id: String,
    pub name: String,
    pub side: Option<Side>,
    pub oem: Option<String>,
}

#[derive(Clone, Copy)]
pub struct Hit {
    pub part: usize,
    /// The number is the part's own, not a superseded or aftermarket one.
    pub exact: bool,
}

#[derive(Default)]
pub struct PartIndex {
    parts: Vec<KnownPart>,
    by_id: HashMap<String, usize>,
    by_number: HashMap<String, Vec<Hit>>,
}

impl PartIndex {
    pub fn build(
        conn: &Connection,
        catalog: &Catalog,
        states: &BTreeMap<String, PartState>,
    ) -> rusqlite::Result<Self> {
        let mut index = Self::default();
        for part in catalog.parts() {
            let at = index.add(&part.id, &part.name, &part.side, &part.oem, states);
            let alternatives = part.alt.iter().filter_map(|alt| alt.reference.as_ref());
            for number in part.old_refs.iter().chain(alternatives) {
                index.add_number(number, at, false);
            }
        }
        for part in custom_parts::all(conn)? {
            let data = &part.data;
            index.add(&part.part_id(), &data.name, &data.side, &data.oem, states);
        }
        Ok(index)
    }

    fn add(
        &mut self,
        id: &str,
        name: &str,
        side: &Option<String>,
        oem: &Option<String>,
        states: &BTreeMap<String, PartState>,
    ) -> usize {
        let at = self.parts.len();
        let replacement = states.get(id).and_then(|state| state.oem_override.as_ref());
        for number in oem.iter().chain(replacement) {
            self.add_number(number, at, true);
        }
        self.by_id.insert(id.to_owned(), at);
        self.parts.push(KnownPart {
            id: id.to_owned(),
            name: name.to_owned(),
            side: side.as_deref().and_then(sheet::side),
            oem: replacement.or(oem.as_ref()).cloned(),
        });
        at
    }

    fn add_number(&mut self, number: &str, part: usize, exact: bool) {
        let number = normalise(number);
        if number.is_empty() {
            return;
        }
        let hits = self.by_number.entry(number).or_default();
        match hits.iter_mut().find(|hit| hit.part == part) {
            Some(hit) => hit.exact |= exact,
            None => hits.push(Hit { part, exact }),
        }
    }

    pub fn part(&self, at: usize) -> &KnownPart {
        &self.parts[at]
    }

    pub fn position(&self, part_id: &str) -> Option<usize> {
        self.by_id.get(part_id).copied()
    }

    pub fn by_id(&self, part_id: &str) -> Option<&KnownPart> {
        self.position(part_id).map(|at| self.part(at))
    }

    pub fn by_number(&self, number: &str) -> &[Hit] {
        self.by_number
            .get(&normalise(number))
            .map_or(&[], Vec::as_slice)
    }
}

/// Everybody groups the digits differently: `31 12 6-758.513`.
pub fn normalise(number: &str) -> String {
    number
        .chars()
        .filter(|c| c.is_alphanumeric())
        .flat_map(char::to_uppercase)
        .collect()
}
