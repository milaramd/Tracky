use std::{
    collections::{HashMap, HashSet},
    path::Path,
};

use anyhow::Context;
use axum::{body::Bytes, extract::State, http::HeaderMap, response::Response};
use serde::Deserialize;

use crate::{
    app::Shared,
    assets::{self, Etag},
};

pub struct Catalog {
    json: Bytes,
    etag: Etag,
    parts: Vec<Part>,
    ids: HashSet<String>,
    /// Shopping categories, by part id and by zone.
    shopping: HashMap<String, String>,
    shopping_zones: HashMap<String, String>,
}

#[derive(Deserialize)]
struct Document {
    categories: Vec<Category>,
}

#[derive(Deserialize)]
struct Category {
    #[serde(default)]
    mg: String,
    #[serde(default)]
    name: String,
    diagrams: Vec<Diagram>,
}

#[derive(Deserialize)]
struct Diagram {
    zone: Option<String>,
    parts: Vec<Part>,
}

#[derive(Deserialize)]
pub struct Part {
    pub id: String,
    #[serde(default)]
    pub name: String,
    pub oem: Option<String>,
    pub side: Option<String>,
    #[serde(default)]
    pub old_refs: Vec<String>,
    #[serde(default)]
    pub alt: Vec<Alternative>,
}

#[derive(Deserialize)]
pub struct Alternative {
    #[serde(rename = "ref")]
    pub reference: Option<String>,
}

impl Catalog {
    pub fn load(data_dir: &Path) -> anyhow::Result<Self> {
        let json = assets::data_file(data_dir, "catalog.json")?
            .context("this build has no catalog.json and there is none in the data directory")?;
        Self::parse(json).context("invalid catalog.json")
    }

    pub fn parse(json: Vec<u8>) -> anyhow::Result<Self> {
        let document: Document = serde_json::from_slice(&json)?;
        let mut shopping = HashMap::new();
        let mut shopping_zones = HashMap::new();
        for category in &document.categories {
            let name = shopping_category(&category.mg).unwrap_or(&category.name);
            if name.is_empty() {
                continue;
            }
            for diagram in &category.diagrams {
                if let Some(zone) = &diagram.zone {
                    let known = shopping_zones.entry(zone.clone());
                    known.or_insert_with(|| name.to_owned());
                }
                let ids = diagram.parts.iter().map(|part| part.id.clone());
                shopping.extend(ids.map(|id| (id, name.to_owned())));
            }
        }
        let parts: Vec<Part> = document
            .categories
            .into_iter()
            .flat_map(|category| category.diagrams)
            .flat_map(|diagram| diagram.parts)
            .collect();
        Ok(Self {
            etag: Etag::of(&json),
            json: json.into(),
            ids: parts.iter().map(|part| part.id.clone()).collect(),
            parts,
            shopping,
            shopping_zones,
        })
    }

    pub fn shopping_category(&self, part_id: &str) -> Option<&str> {
        self.shopping.get(part_id).map(String::as_str)
    }

    pub fn shopping_category_of_zone(&self, zone: &str) -> Option<&str> {
        self.shopping_zones.get(zone).map(String::as_str)
    }

    #[cfg(test)]
    pub fn json(&self) -> &[u8] {
        &self.json
    }

    pub fn contains(&self, part_id: &str) -> bool {
        self.ids.contains(part_id)
    }

    pub fn part_ids(&self) -> impl Iterator<Item = &str> {
        self.ids.iter().map(String::as_str)
    }

    /// In catalogue order.
    pub fn parts(&self) -> &[Part] {
        &self.parts
    }
}

/// Several main groups of the catalogue make one category of the shopping list.
fn shopping_category(main_group: &str) -> Option<&'static str> {
    Some(match main_group {
        "00" => "Service",
        "11" | "12" | "13" | "16" | "18" | "22" => "Engine",
        "17" => "Cooling",
        "21" | "23" | "25" | "26" => "Drivetrain",
        "31" | "33" => "Suspension",
        "32" => "Steering",
        "34" | "35" => "Brakes",
        "36" => "Wheels",
        "41" | "51" => "Body",
        "52" | "64" | "72" => "Interior",
        "61" | "62" | "63" | "65" => "Electrics",
        _ => return None,
    })
}

pub async fn get(State(app): State<Shared>, headers: HeaderMap) -> Response {
    let catalog = &app.catalog;
    assets::revalidated(
        &headers,
        &catalog.etag,
        "application/json",
        catalog.json.clone(),
    )
}
