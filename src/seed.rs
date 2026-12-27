use std::path::Path;

use anyhow::{Context, anyhow};
use rusqlite::Connection;
use serde::{Deserialize, de::DeserializeOwned};
use serde_json::Value;

use crate::{
    assets, car,
    custom_parts::{self, CustomPart, CustomPartData},
    error::ApiError,
    input::{self, Object, Validate},
    legacy::{self, PartPrice},
    parts::{self, PartState},
    pins::{self, PinData},
    purchases,
};

/// Initial content of a new database.
#[derive(Default, Deserialize)]
#[serde(default)]
pub struct Seed {
    car: Object,
    part_states: Vec<Object>,
    custom_parts: Vec<Object>,
    pins: Vec<Object>,
}

pub fn load(data_dir: &Path) -> anyhow::Result<Seed> {
    match assets::data_file(data_dir, "seed.json")? {
        Some(json) => serde_json::from_slice(&json).context("invalid seed.json"),
        None => Ok(Seed::default()),
    }
}

pub fn apply(conn: &Connection, seed: &Seed) -> anyhow::Result<()> {
    car::validate(&seed.car).map_err(|message| anyhow!("car: {message}"))?;
    car::store(conn, &seed.car)?;

    for (index, fields) in seed.custom_parts.iter().enumerate() {
        let data: CustomPartData = parse("custom_parts", index, fields)?;
        let id = match fields.get("id") {
            None | Some(Value::Null) => None,
            Some(id) => Some(
                id.as_str()
                    .and_then(custom_parts::parse_id)
                    .with_context(|| format!("custom_parts[{index}]: ids look like custom/12"))?,
            ),
        };
        match id {
            Some(id) => custom_parts::restore(conn, &CustomPart { id, data })?,
            None => {
                custom_parts::insert(conn, &data)?;
            }
        }
    }
    let mut prices = Vec::new();
    for (index, fields) in seed.part_states.iter().enumerate() {
        let part_id = fields
            .get("part_id")
            .and_then(Value::as_str)
            .with_context(|| format!("part_states[{index}]: part_id is required"))?;
        let state: PartState = parse("part_states", index, fields)?;
        parts::store(conn, part_id, &state)?;
        let price: PartPrice = parse("part_states", index, fields)?;
        prices.push((part_id.to_owned(), state, price));
    }
    for purchase in legacy::purchases(prices, &[]) {
        purchases::store(conn, &purchase)?;
    }
    for (index, fields) in seed.pins.iter().enumerate() {
        let data: PinData = parse("pins", index, fields)?;
        pins::insert(conn, &data)?;
    }
    Ok(())
}

fn parse<T: DeserializeOwned + Validate>(
    list: &str,
    index: usize,
    fields: &Object,
) -> anyhow::Result<T> {
    input::parse(fields.clone())
        .map_err(|err: ApiError| anyhow!("{list}[{index}]: {}", err.message))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{catalog::Catalog, db::Db};

    /// Guards the real files in data/, whatever they currently contain.
    #[test]
    fn embedded_data_is_usable() {
        let dir = tempfile::tempdir().unwrap();
        let catalog = Catalog::load(dir.path()).unwrap();
        let seed = load(dir.path()).unwrap();
        for state in &seed.part_states {
            let id = state["part_id"].as_str().unwrap();
            assert!(
                catalog.contains(id) || id.starts_with("custom/"),
                "seed.json refers to unknown part {id}"
            );
        }
        Db::open(&dir.path().join("e46.db"), &seed).unwrap();
    }
}
