use std::{collections::HashSet, path::Path};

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
}

#[derive(Deserialize)]
struct Document {
    categories: Vec<Category>,
}

#[derive(Deserialize)]
struct Category {
    diagrams: Vec<Diagram>,
}

#[derive(Deserialize)]
struct Diagram {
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
        })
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

pub async fn get(State(app): State<Shared>, headers: HeaderMap) -> Response {
    let catalog = &app.catalog;
    assets::revalidated(
        &headers,
        &catalog.etag,
        "application/json",
        catalog.json.clone(),
    )
}
