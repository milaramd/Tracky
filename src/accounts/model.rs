//! The 3D model and catalogue of a car, uploaded by its owner. `body.glb` and
//! `mech.glb` are shown together, `models.json` links their nodes to part ids. What is
//! missing in the car folder comes from the built-in E46.

use std::{
    collections::{BTreeMap, BTreeSet, HashSet},
    fs::{self, File},
    io::{self, BufReader, Read},
    path::{Path as FsPath, PathBuf},
    sync::{Arc, OnceLock},
};

use axum::{
    Json, Router,
    body::Body,
    extract::{DefaultBodyLimit, Multipart, State, multipart::Field},
    http::{HeaderMap, StatusCode, header},
    response::Response,
    routing::get,
};
use serde::Deserialize;
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use tempfile::TempDir;
use tokio::io::AsyncWriteExt;
use tokio_util::io::ReaderStream;

use crate::{
    app::Shared,
    assets::{self, Etag},
    catalog::Catalog,
    error::{ApiError, ApiResult},
    input::{self, Path},
    parts, photos, quota,
};

const DIR: &str = "models";
const LINKS: &str = "models.json";
const CATALOG: &str = "catalog.json";
const GLBS: [&str; 2] = ["body.glb", "mech.glb"];

const MAX_GLB: u64 = 64 * 1024 * 1024;
const MAX_JSON: u64 = 8 * 1024 * 1024;
const MAX_REQUEST: usize = 2 * (MAX_GLB + MAX_JSON) as usize + 64 * 1024;
const MAX_NODES: usize = 5_000;
const MAX_PARTS: usize = 20_000;
/// Offenders named in one message.
const NAMED: usize = 8;

/// Needs nothing the viewer does not have.
const EXTENSIONS: [&str; 5] = [
    "KHR_lights_punctual",
    "KHR_mesh_quantization",
    "KHR_texture_transform",
    "EXT_texture_webp",
    "EXT_mesh_gpu_instancing",
];

pub fn routes(app: Shared) -> Router {
    Router::new()
        .route(
            "/api/model",
            get(show)
                .post(upload)
                .delete(reset)
                .layer(DefaultBodyLimit::max(MAX_REQUEST)),
        )
        .route("/models/{file}", get(serve))
        .with_state(app)
}

pub async fn serve(
    State(app): State<Shared>,
    Path(name): Path<String>,
    headers: HeaderMap,
) -> ApiResult<Response> {
    let content_type = match name.as_str() {
        LINKS => "application/json",
        name if GLBS.contains(&name) => "model/gltf-binary",
        _ => return assets::file(&format!("{DIR}/{name}"), &headers),
    };
    let file = match tokio::fs::File::open(app.data_dir.join(DIR).join(&name)).await {
        Err(err) if err.kind() == io::ErrorKind::NotFound => {
            return assets::file(&format!("{DIR}/{name}"), &headers);
        }
        file => file?,
    };
    let meta = file.metadata().await?;
    let version = format!("{name} {} {:?}", meta.len(), meta.modified()?);
    let etag = Etag::of(version.as_bytes());
    if etag.matches(&headers) {
        return Ok(assets::revalidated(
            &headers,
            &etag,
            content_type,
            "".into(),
        ));
    }
    let mut response = assets::revalidated(&headers, &etag, content_type, "".into());
    response
        .headers_mut()
        .insert(header::CONTENT_LENGTH, meta.len().into());
    *response.body_mut() = Body::from_stream(ReaderStream::new(file));
    Ok(response)
}

/// Which of the files are the owner's own.
pub async fn info(dir: PathBuf) -> ApiResult<Value> {
    Ok(tokio::task::spawn_blocking(move || {
        let own = |name: &str| dir.join(DIR).join(name).exists();
        json!({
            "body": own(GLBS[0]),
            "mech": own(GLBS[1]),
            "links": own(LINKS),
            "catalog": dir.join(CATALOG).exists(),
            "only_body": only_body(&dir),
        })
    })
    .await?)
}

async fn show(State(app): State<Shared>) -> ApiResult<Json<Value>> {
    info(app.data_dir.clone()).await.map(Json)
}

async fn reset(State(app): State<Shared>) -> ApiResult<StatusCode> {
    tokio::task::spawn_blocking(move || {
        let staging = staging(&app.data_dir)?;
        for name in [DIR, CATALOG] {
            move_away(&app.data_dir.join(name), &staging.path().join(name))?;
        }
        Ok(StatusCode::NO_CONTENT)
    })
    .await?
}

/// Has the prefix of photo uploads, so a crash leaves nothing behind for long.
fn staging(data_dir: &FsPath) -> io::Result<TempDir> {
    tempfile::Builder::new()
        .prefix(photos::STAGING_PREFIX)
        .tempdir_in(data_dir)
}

fn move_away(from: &FsPath, to: &FsPath) -> io::Result<()> {
    match fs::rename(from, to) {
        Err(err) if err.kind() == io::ErrorKind::NotFound => Ok(()),
        done => done,
    }
}

async fn upload(State(app): State<Shared>, mut form: Multipart) -> ApiResult<Json<Value>> {
    let staging = staging(&app.data_dir)?;
    let mut room = app.room(false)?;
    let mut sent = HashSet::new();
    let mut only_body = None;
    while let Some(field) = form.next_field().await.map_err(photos::multipart_error)? {
        let (name, max) = match field.name().unwrap_or_default() {
            "body" => (GLBS[0], MAX_GLB),
            "mech" => (GLBS[1], MAX_GLB),
            "links" => (LINKS, MAX_JSON),
            "catalog" => (CATALOG, MAX_JSON),
            "only_body" => {
                let value = field.text().await.map_err(photos::multipart_error)?;
                only_body = Some(value == "1");
                continue;
            }
            _ => continue,
        };
        if !sent.insert(name) {
            return Err(ApiError::bad_request(format!("{name} was sent twice")));
        }
        room -= save(field, &staging.path().join(name), name, max, room).await?;
    }
    if sent.is_empty() && only_body.is_none() {
        return Err(ApiError::bad_request("no file in the upload"));
    }
    let upload = Upload {
        staging,
        sent,
        only_body,
    };
    tokio::task::spawn_blocking(move || upload.publish(&app)).await?
}

async fn save(
    mut field: Field<'_>,
    path: &FsPath,
    name: &str,
    max: u64,
    room: u64,
) -> ApiResult<u64> {
    let mut file = tokio::fs::File::create(path).await?;
    let mut size = 0;
    while let Some(chunk) = field.chunk().await.map_err(photos::multipart_error)? {
        size += chunk.len() as u64;
        if size > max {
            return Err(ApiError::too_large(format!(
                "{name} is larger than {}",
                quota::megabytes(max)
            )));
        }
        if size > room {
            return Err(ApiError::new(
                StatusCode::INSUFFICIENT_STORAGE,
                "your storage is full: delete photos or a model first",
            ));
        }
        file.write_all(&chunk).await?;
    }
    file.sync_all().await?;
    Ok(size)
}

#[derive(Deserialize)]
struct Links {
    #[serde(default)]
    files: Vec<ModelFile>,
    nodes: BTreeMap<String, Vec<String>>,
}

#[derive(Clone, Deserialize, serde::Serialize)]
struct ModelFile {
    url: String,
    bytes: u64,
}

struct Upload {
    staging: TempDir,
    sent: HashSet<&'static str>,
    only_body: Option<bool>,
}

fn only_body(dir: &FsPath) -> bool {
    let links = fs::read(dir.join(DIR).join(LINKS)).unwrap_or_default();
    serde_json::from_slice::<Links>(&links).is_ok_and(|links| links.files.len() == 1)
}

impl Upload {
    /// Nothing changes unless everything fits together.
    fn publish(self, app: &Shared) -> ApiResult<Json<Value>> {
        let own = app.data_dir.join(DIR);
        let new = self.staging.path().join("new");
        fs::create_dir(&new)?;
        let only_body = self.only_body.unwrap_or_else(|| only_body(&app.data_dir));

        let mut files = Vec::new();
        let mut nodes = BTreeSet::new();
        for name in GLBS {
            let sent = self.staging.path().join(name);
            if only_body && name != GLBS[0] {
                if self.sent.contains(name) {
                    return Err(ApiError::bad_request(
                        "mech.glb was sent, but also that body.glb is the whole car",
                    ));
                }
                continue;
            }
            let path = if self.sent.contains(name) {
                sent
            } else {
                own.join(name)
            };
            if path.exists() {
                let refused = |message| ApiError::bad_request(format!("{name}: {message}"));
                let model = Glb::read(&path)?.map_err(refused)?;
                nodes.extend(model.zones_checked(known_zones()).map_err(refused)?);
                files.push(ModelFile {
                    url: format!("/{DIR}/{name}?v={}", hash(&path)?),
                    bytes: fs::metadata(&path)?.len(),
                });
                fs::hard_link(&path, new.join(name))
                    .or_else(|_| fs::copy(&path, new.join(name)).map(drop))?;
            } else if only_body {
                return Err(ApiError::bad_request(
                    "the built-in body cannot be the whole car: send a body.glb",
                ));
            } else {
                let model = Glb::builtin(name)?;
                nodes.extend(model.mesh_names());
                let link = format!("/{DIR}/{name}");
                let builtin = builtin_links()?.files.into_iter();
                files.extend(builtin.filter(|file| file.url.starts_with(&link)));
            }
        }

        let sent_catalog = match self.read(CATALOG)? {
            Some(json) => Some(
                check_catalog(json)
                    .map_err(|message| ApiError::bad_request(format!("{CATALOG}: {message}")))?,
            ),
            None => None,
        };
        let catalog = sent_catalog.as_ref().unwrap_or(&app.catalog);

        let (links, dropped) = match self.read(LINKS)? {
            Some(json) => {
                let links = parse_links(&json, &nodes, catalog)
                    .map_err(|message| ApiError::bad_request(format!("{LINKS}: {message}")))?;
                (links, 0)
            }
            None => {
                let current = fs::read(own.join(LINKS)).ok();
                let current = current.and_then(|json| serde_json::from_slice(&json).ok());
                let links: Links = current.map_or_else(builtin_links, Ok)?;
                keep_valid(links.nodes, &nodes, catalog)
            }
        };
        let linked = links.len();
        fs::write(
            new.join(LINKS),
            serde_json::to_vec(&json!({ "files": files, "nodes": links }))?,
        )?;

        move_away(&own, &self.staging.path().join("old"))?;
        fs::rename(&new, &own)?;
        if self.sent.contains(CATALOG) {
            fs::rename(
                self.staging.path().join(CATALOG),
                app.data_dir.join(CATALOG),
            )?;
        }
        Ok(Json(json!({
            "ok": true,
            "nodes": nodes.len(),
            "linked": linked,
            // Links to nodes or parts that are no longer there.
            "dropped": dropped,
        })))
    }

    fn read(&self, name: &str) -> ApiResult<Option<Vec<u8>>> {
        Ok(match self.sent.contains(name) {
            true => Some(fs::read(self.staging.path().join(name))?),
            false => None,
        })
    }
}

fn hash(path: &FsPath) -> io::Result<String> {
    let mut hash = Sha256::new();
    let mut file = File::open(path)?;
    let mut buffer = vec![0; 1024 * 1024];
    loop {
        match file.read(&mut buffer)? {
            0 => return Ok(hex::encode(&hash.finalize()[..8])),
            size => hash.update(&buffer[..size]),
        }
    }
}

fn some_of<T: AsRef<str>>(names: &[T]) -> String {
    let mut text = names[..names.len().min(NAMED)]
        .iter()
        .map(|name| name.as_ref().chars().take(80).collect::<String>())
        .collect::<Vec<_>>()
        .join(", ");
    if names.len() > NAMED {
        text += &format!(" and {} more", names.len() - NAMED);
    }
    text
}

fn parse_links(
    json: &[u8],
    nodes: &BTreeSet<String>,
    catalog: &Catalog,
) -> Result<BTreeMap<String, Vec<String>>, String> {
    let links: Links = serde_json::from_slice(json).map_err(|err| err.to_string())?;
    let missing: Vec<_> = links.nodes.keys().filter(|n| !nodes.contains(*n)).collect();
    if !missing.is_empty() {
        return Err(format!("not in the model: {}", some_of(&missing)));
    }
    let ids: BTreeSet<_> = links.nodes.values().flatten().collect();
    let unknown: Vec<_> = ids.into_iter().filter(|id| !catalog.contains(id)).collect();
    if !unknown.is_empty() {
        return Err(format!("not in the catalogue: {}", some_of(&unknown)));
    }
    Ok(links
        .nodes
        .into_iter()
        .filter(|(_, ids)| !ids.is_empty())
        .collect())
}

fn keep_valid(
    links: BTreeMap<String, Vec<String>>,
    nodes: &BTreeSet<String>,
    catalog: &Catalog,
) -> (BTreeMap<String, Vec<String>>, usize) {
    let before = links.len();
    let kept: BTreeMap<_, _> = links
        .into_iter()
        .filter(|(node, _)| nodes.contains(node))
        .map(|(node, mut ids)| {
            ids.retain(|id| catalog.contains(id));
            (node, ids)
        })
        .filter(|(_, ids)| !ids.is_empty())
        .collect();
    let dropped = before - kept.len();
    (kept, dropped)
}

fn builtin_links() -> ApiResult<Links> {
    let json = assets::builtin(&format!("{DIR}/{LINKS}"))
        .ok_or_else(|| anyhow::anyhow!("no built-in {LINKS}"))?;
    Ok(serde_json::from_slice(&json)?)
}

#[derive(Deserialize)]
struct Glb {
    #[serde(default)]
    nodes: Vec<Node>,
    #[serde(default)]
    buffers: Vec<Source>,
    #[serde(default)]
    images: Vec<Source>,
    #[serde(default, rename = "extensionsRequired")]
    extensions: Vec<String>,
}

#[derive(Deserialize)]
struct Node {
    name: Option<String>,
    mesh: Option<u32>,
}

#[derive(Deserialize)]
struct Source {
    uri: Option<String>,
}

impl Glb {
    /// The inner error is for the owner of the file.
    fn read(path: &FsPath) -> io::Result<Result<Self, String>> {
        let file = File::open(path)?;
        let size = file.metadata()?.len();
        Ok(Self::parse(BufReader::new(file), size))
    }

    fn builtin(name: &str) -> anyhow::Result<Self> {
        let content = assets::builtin(&format!("{DIR}/{name}"))
            .ok_or_else(|| anyhow::anyhow!("no built-in {name}"))?;
        Self::parse(&*content, content.len() as u64)
            .map_err(|message| anyhow::anyhow!("built-in {name}: {message}"))
    }

    fn parse(mut file: impl Read, size: u64) -> Result<Self, String> {
        let mut header = [0; 20];
        file.read_exact(&mut header)
            .map_err(|_| "too short for a GLB file")?;
        let word = |at: usize| u32::from_le_bytes([0, 1, 2, 3].map(|i| header[at + i]));
        if &header[..4] != b"glTF" {
            return Err("not a GLB file: export as glTF Binary (.glb)".into());
        }
        if word(4) != 2 {
            return Err(format!("glTF version {} is not supported, only 2", word(4)));
        }
        if u64::from(word(8)) != size {
            return Err(format!(
                "incomplete: the header says {} bytes, the file has {size}",
                word(8)
            ));
        }
        let length = u64::from(word(12));
        if &header[16..20] != b"JSON" || length > size - 20 || length > MAX_JSON {
            return Err("damaged: it does not start with a valid JSON chunk".into());
        }
        let mut json = Vec::new();
        file.take(length)
            .read_to_end(&mut json)
            .map_err(|_| "cannot be read")?;
        let glb: Self = serde_json::from_slice(&json).map_err(|err| format!("damaged: {err}"))?;
        glb.check()?;
        Ok(glb)
    }

    fn check(&self) -> Result<(), String> {
        let outside = |source: &Source| source.uri.is_some();
        if self.buffers.iter().chain(&self.images).any(outside) {
            return Err("refers to other files: export with textures and buffers inside".into());
        }
        let unsupported: Vec<_> = self
            .extensions
            .iter()
            .filter(|name| {
                !name.starts_with("KHR_materials_") && !EXTENSIONS.contains(&name.as_str())
            })
            .collect();
        if !unsupported.is_empty() {
            return Err(format!(
                "needs {}: export without compression",
                some_of(&unsupported)
            ));
        }
        if self.nodes.len() > MAX_NODES {
            return Err(format!("has more than {MAX_NODES} nodes"));
        }
        if self.nodes.iter().all(|node| node.mesh.is_none()) {
            return Err("has no meshes".into());
        }
        Ok(())
    }

    fn mesh_names(&self) -> impl Iterator<Item = String> {
        self.nodes
            .iter()
            .filter(|node| node.mesh.is_some())
            .filter_map(|node| Some(plain(node.name.as_deref()?).to_owned()))
    }

    /// The names of all meshes, if they follow `zone__part` with zones the app knows.
    fn zones_checked(&self, zones: &HashSet<String>) -> Result<BTreeSet<String>, String> {
        let part = |text: &str| {
            !text.is_empty()
                && text
                    .bytes()
                    .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'-' | b'_'))
        };
        let mut names = BTreeSet::new();
        let (mut badly_named, mut unknown) = (Vec::new(), BTreeSet::new());
        for node in self.nodes.iter().filter(|node| node.mesh.is_some()) {
            let name = plain(node.name.as_deref().unwrap_or("(no name)"));
            match name.split_once("__") {
                Some((zone, rest)) if part(zone) && part(rest) => {
                    if !zones.contains(zone) {
                        unknown.insert(zone);
                    }
                    names.insert(name.to_owned());
                }
                _ => badly_named.push(name),
            }
        }
        if !badly_named.is_empty() {
            return Err(format!(
                "every mesh is named zone__part, like hood__panel; these are not: {}",
                some_of(&badly_named)
            ));
        }
        if !unknown.is_empty() {
            let unknown: Vec<_> = unknown.into_iter().collect();
            return Err(format!(
                "unknown zones: {}. The first half of a mesh name is one of the zones of the \
                 built-in models.json",
                some_of(&unknown)
            ));
        }
        Ok(names)
    }
}

/// The viewer drops the number that an exporter adds to a repeated name.
fn plain(name: &str) -> &str {
    match name.rsplit_once('_') {
        Some((start, digits))
            if !digits.is_empty() && digits.bytes().all(|b| b.is_ascii_digit()) =>
        {
            start
        }
        _ => name,
    }
}

/// All zones of the built-in models and catalogue.
fn known_zones() -> &'static HashSet<String> {
    static ZONES: OnceLock<HashSet<String>> = OnceLock::new();
    ZONES.get_or_init(|| {
        let mut zones: HashSet<String> = GLBS
            .iter()
            .filter_map(|name| Glb::builtin(name).ok())
            .flat_map(|glb| glb.mesh_names().collect::<Vec<_>>())
            .filter_map(|name| Some(name.split_once("__")?.0.to_owned()))
            .collect();
        let catalog = assets::builtin_data(CATALOG).unwrap_or_default();
        if let Ok(catalog) = serde_json::from_slice::<CheckedCatalog>(&catalog) {
            let diagrams = catalog.categories.into_iter().flat_map(|c| c.diagrams);
            for diagram in diagrams {
                zones.extend(diagram.parts.into_iter().filter_map(|part| part.zone));
                zones.insert(diagram.zone);
            }
        }
        zones
    })
}

/// What the page relies on.
#[derive(Deserialize)]
struct CheckedCatalog {
    #[allow(dead_code)]
    car: CheckedCar,
    categories: Vec<CheckedCategory>,
}

#[derive(Deserialize)]
#[allow(dead_code)]
struct CheckedCar {
    name: String,
    body: String,
    type_code: String,
    production: Option<CheckedProduction>,
}

#[derive(Deserialize)]
#[allow(dead_code)]
struct CheckedProduction {
    month_no: u32,
    month_total: u32,
    total_no: u32,
    total: u32,
}

#[derive(Deserialize)]
struct CheckedCategory {
    #[allow(dead_code)]
    mg: String,
    #[allow(dead_code)]
    name: String,
    diagrams: Vec<CheckedDiagram>,
}

#[derive(Deserialize)]
struct CheckedDiagram {
    id: String,
    #[allow(dead_code)]
    name: String,
    zone: String,
    url: Option<String>,
    parts: Vec<CheckedPart>,
}

#[derive(Deserialize)]
struct CheckedPart {
    id: String,
    #[allow(dead_code)]
    name: String,
    zone: Option<String>,
    side: Option<String>,
    conf: Option<String>,
}

fn check_catalog(json: Vec<u8>) -> Result<Arc<Catalog>, String> {
    let checked: CheckedCatalog = serde_json::from_slice(&json).map_err(|err| err.to_string())?;
    let zones = known_zones();
    let (mut diagrams, mut ids) = (HashSet::new(), HashSet::new());
    for diagram in checked.categories.iter().flat_map(|c| &c.diagrams) {
        let at = |message: String| format!("diagram {:?}: {message}", diagram.id);
        if !diagrams.insert(&diagram.id) {
            return Err(at("the id is used twice".into()));
        }
        input::optional_url("url", &mut diagram.url.clone()).map_err(at)?;
        let part_zones = diagram.parts.iter().filter_map(|part| part.zone.as_ref());
        if let Some(zone) = part_zones
            .chain([&diagram.zone])
            .find(|zone| !zones.contains(*zone))
        {
            return Err(at(format!("unknown zone {zone:?}")));
        }
        for part in &diagram.parts {
            let at = |message: String| format!("part {:?}: {message}", part.id);
            parts::valid_id(&part.id).map_err(at)?;
            if part.id.starts_with("custom/") {
                return Err(at("ids must not start with custom/".into()));
            }
            if !ids.insert(&part.id) {
                return Err(at("the id is used twice".into()));
            }
            if !matches!(part.side.as_deref(), None | Some("L" | "R")) {
                return Err(at("side must be L, R or null".into()));
            }
            let known = [None, Some("exact"), Some("e46"), Some("unverified")];
            if !known.contains(&part.conf.as_deref()) {
                return Err(at("conf must be exact, e46 or unverified".into()));
            }
        }
    }
    if ids.is_empty() || ids.len() > MAX_PARTS {
        return Err(format!("must have 1 to {MAX_PARTS} parts"));
    }
    drop(checked);
    Catalog::parse(json)
        .map(Arc::new)
        .map_err(|err| format!("{err:#}"))
}

#[cfg(test)]
mod tests {
    use super::*;

    /// The built-in files obey the rules for uploads, and the page knows no zone that
    /// an upload could not use.
    #[test]
    fn built_in_files_pass_their_own_checks() {
        let mut nodes = BTreeSet::new();
        for name in GLBS {
            let glb = Glb::builtin(name).unwrap();
            nodes.extend(glb.zones_checked(known_zones()).unwrap());
        }
        let json = assets::builtin_data(CATALOG).unwrap().into_owned();
        let catalog = check_catalog(json).unwrap();
        let links = assets::builtin("models/models.json").unwrap();
        assert!(parse_links(&links, &nodes, &catalog).unwrap().len() > 100);

        let page = assets::builtin("app/zones.js").unwrap();
        let page = std::str::from_utf8(&page).unwrap();
        for zone in ["hood", "floor", "sill", "airbags"] {
            assert!(page.contains(&format!("['{zone}'")) && known_zones().contains(zone));
        }
    }

    #[test]
    fn repeated_names() {
        assert_eq!(plain("wheel__rim_2"), "wheel__rim");
        assert_eq!(plain("wheel__rim"), "wheel__rim");
        assert_eq!(plain("hood__panel_a"), "hood__panel_a");
    }
}
