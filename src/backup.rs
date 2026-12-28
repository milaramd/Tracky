use std::{
    collections::{BTreeMap, HashSet},
    fs::File,
    io::{self, Read, Seek, SeekFrom, Write},
    path::Path,
};

use anyhow::Context;
use axum::{
    Json,
    body::{Body, Bytes},
    extract::{FromRequest, Multipart, Request, State},
    http::header,
    response::{IntoResponse, Response},
};
use chrono::Utc;
use futures_util::{Stream, StreamExt};
use rusqlite::Connection;
use serde::{Deserialize, Serialize, de::DeserializeOwned};
use serde_json::{Value, json};
use tokio::io::AsyncWriteExt;
use tokio_util::io::ReaderStream;
use zip::{CompressionMethod, ZipArchive, ZipWriter, write::SimpleFileOptions};

use crate::{
    app::Shared,
    car,
    custom_parts::{self, CustomPart},
    db::now,
    error::{ApiError, ApiResult},
    events::{self, Event},
    imaging,
    input::{self, Object, Query, Validate},
    legacy::{self, PartPrice},
    parts::{self, PartState},
    photos::{self, Photo, Staging},
    pins::{self, Pin},
    purchases::{self, Purchase},
};

const FORMAT: &str = "e46-backup";
/// 2 added `purchases`, 3 their category, optional and choice.
const VERSION: u32 = 3;
const MANIFEST: &str = "backup.json";

const MAX_ARCHIVE: u64 = 8 * 1024 * 1024 * 1024;
const MAX_ENTRIES: usize = 50_000;
const MAX_MANIFEST: u64 = 64 * 1024 * 1024;

#[derive(Serialize)]
struct Backup {
    format: &'static str,
    version: u32,
    created_at: String,
    car: Object,
    parts: BTreeMap<String, PartState>,
    custom_parts: Vec<CustomPart>,
    pins: Vec<Pin>,
    photos: Vec<Photo>,
    events: Vec<Event>,
    purchases: Vec<Purchase>,
}

impl Backup {
    fn read(conn: &mut Connection) -> ApiResult<Self> {
        let tx = conn.transaction()?;
        Ok(Self {
            format: FORMAT,
            version: VERSION,
            created_at: now(),
            car: car::load(&tx)?,
            parts: parts::all(&tx)?,
            custom_parts: custom_parts::all(&tx)?,
            pins: pins::all(&tx)?,
            photos: photos::all(&tx)?,
            events: events::all(&tx, None)?,
            purchases: purchases::all(&tx)?,
        })
    }
}

pub async fn export(State(app): State<Shared>) -> ApiResult<Response> {
    let backup = app.db.call(Backup::read).await?;
    let shared = app.clone();
    let file = tokio::task::spawn_blocking(move || write_archive(&shared.data_dir, backup))
        .await?
        .context("cannot write the backup")?;

    let length = file.metadata()?.len();
    let name = format!("e46-backup-{}.zip", Utc::now().format("%Y-%m-%d"));
    let headers = [
        (header::CONTENT_TYPE, "application/zip".to_owned()),
        (header::CONTENT_LENGTH, length.to_string()),
        (
            header::CONTENT_DISPOSITION,
            format!("attachment; filename=\"{name}\""),
        ),
    ];
    let body = Body::from_stream(ReaderStream::new(tokio::fs::File::from_std(file)));
    Ok((headers, body).into_response())
}

/// The database is not locked meanwhile, so photos deleted in between are left out
/// and the manifest, written last, lists only those that made it.
fn write_archive(data_dir: &Path, mut backup: Backup) -> anyhow::Result<File> {
    let mut zip = ZipWriter::new(tempfile::tempfile_in(data_dir)?);
    let stored = SimpleFileOptions::default().compression_method(CompressionMethod::Stored);
    let mut included = HashSet::new();
    for photo in &backup.photos {
        let name = photos::file_name(&photo.id);
        let mut file = match File::open(data_dir.join(photos::PHOTOS_DIR).join(&name)) {
            Err(err) if err.kind() == io::ErrorKind::NotFound => {
                tracing::warn!("photo {name} is missing, not exported");
                continue;
            }
            file => file?,
        };
        zip.start_file(format!("{}/{name}", photos::PHOTOS_DIR), stored)?;
        io::copy(&mut file, &mut zip)?;
        included.insert(photo.id.clone());
    }
    backup.photos.retain(|photo| included.contains(&photo.id));

    let deflated = SimpleFileOptions::default().compression_method(CompressionMethod::Deflated);
    zip.start_file(MANIFEST, deflated)?;
    zip.write_all(&serde_json::to_vec_pretty(&backup)?)?;
    let mut file = zip.finish()?;
    file.seek(SeekFrom::Start(0))?;
    Ok(file)
}

#[derive(Deserialize)]
pub struct Confirmation {
    confirm: Option<String>,
}

/// Takes the archive as the plain request body or as the first file of a form.
pub async fn import(
    State(app): State<Shared>,
    Query(query): Query<Confirmation>,
    req: Request,
) -> ApiResult<Json<Value>> {
    if query.confirm.as_deref() != Some("replace") {
        return Err(ApiError::bad_request(
            "importing replaces everything, add ?confirm=replace",
        ));
    }
    let archive = receive(&app, req).await?;

    let _permit = app.imaging.acquire().await?;
    let shared = app.clone();
    let restored = tokio::task::spawn_blocking(move || {
        Restored::read(&shared.data_dir, archive, shared.room(true)?)
    })
    .await??;
    let shared = app.clone();
    let imported = app
        .db
        .call(move |conn| restored.replace_all(conn, &shared.data_dir))
        .await?;
    Ok(Json(json!({ "ok": true, "imported": imported })))
}

async fn receive(app: &Shared, req: Request) -> ApiResult<File> {
    let is_form = req
        .headers()
        .get(header::CONTENT_TYPE)
        .and_then(|value| value.to_str().ok())
        .is_some_and(|value| value.starts_with("multipart/form-data"));
    let file = tempfile::tempfile_in(&app.data_dir)?;
    if !is_form {
        return save(req.into_body().into_data_stream(), file).await;
    }
    let mut form = Multipart::from_request(req, app)
        .await
        .map_err(|err| ApiError::new(err.status(), err.body_text()))?;
    while let Some(field) = form.next_field().await.map_err(photos::multipart_error)? {
        if field.file_name().is_some() {
            return save(field, file).await;
        }
    }
    Err(ApiError::bad_request("no file in the upload"))
}

async fn save<S, E>(mut chunks: S, file: File) -> ApiResult<File>
where
    S: Stream<Item = Result<Bytes, E>> + Unpin,
{
    let mut file = tokio::fs::File::from_std(file);
    let mut size = 0;
    while let Some(chunk) = chunks.next().await {
        let chunk = chunk.map_err(|_| ApiError::bad_request("the upload was interrupted"))?;
        size += chunk.len() as u64;
        if size > MAX_ARCHIVE {
            return Err(ApiError::too_large("the backup is too large"));
        }
        file.write_all(&chunk).await?;
    }
    file.flush().await?;
    Ok(file.into_std().await)
}

/// A fully checked backup, with its photos ready to be moved in place.
struct Restored {
    car: Object,
    parts: BTreeMap<String, PartState>,
    custom_parts: Vec<CustomPart>,
    pins: Vec<Pin>,
    photos: Vec<Photo>,
    events: Vec<Event>,
    purchases: Vec<Purchase>,
    staging: Staging,
}

#[derive(Deserialize)]
struct Manifest {
    format: String,
    version: u32,
    car: Object,
    parts: BTreeMap<String, Object>,
    custom_parts: Vec<Object>,
    pins: Vec<Object>,
    photos: Vec<Object>,
    events: Vec<Object>,
    purchases: Option<Vec<Object>>,
}

impl Restored {
    fn read(data_dir: &Path, archive: File, room: u64) -> ApiResult<Self> {
        // Photos hardly compress: an archive that unpacks to far more than its own
        // size is not one of ours.
        let mut budget = archive.metadata()?.len().saturating_mul(4) + MAX_MANIFEST;
        let mut zip = ZipArchive::new(archive)
            .map_err(|err| ApiError::bad_request(format!("not a readable zip file: {err}")))?;
        check_entries(&mut zip)?;

        let manifest = read_entry(&mut zip, MANIFEST, MAX_MANIFEST, &mut budget)?;
        let manifest: Manifest = serde_json::from_slice(&manifest)
            .map_err(|err| ApiError::bad_request(format!("invalid {MANIFEST}: {err}")))?;
        if manifest.format != FORMAT || !(1..=VERSION).contains(&manifest.version) {
            return Err(ApiError::bad_request("unknown backup format or version"));
        }
        car::validate(&manifest.car).map_err(ApiError::bad_request)?;
        let mut parts = BTreeMap::new();
        let mut prices = Vec::new();
        for (id, fields) in manifest.parts {
            parts::valid_id(&id).map_err(ApiError::bad_request)?;
            let state: PartState = input::parse(fields.clone())?;
            if manifest.purchases.is_none() {
                let price: PartPrice = input::parse(fields)?;
                prices.push((id.clone(), state.clone(), price));
            }
            parts.insert(id, state);
        }
        let custom_parts = unique(manifest.custom_parts, |part: &CustomPart| part.id)?;
        let pins = unique(manifest.pins, |pin: &Pin| pin.id)?;
        let events = unique(manifest.events, |event: &Event| event.id)?;
        let purchases = match manifest.purchases {
            Some(purchases) => unique(purchases, |purchase: &Purchase| purchase.id)?,
            None => legacy::purchases(prices, &events),
        };
        let mut photos = unique(manifest.photos, |photo: &Photo| photo.id.clone())?;

        let staging = Staging::new(data_dir, room)?;
        for photo in &mut photos {
            let name = format!("{}/{}", photos::PHOTOS_DIR, photos::file_name(&photo.id));
            let content = read_entry(&mut zip, &name, photos::MAX_FILE as u64, &mut budget)?;
            let processed = imaging::restore(content).map_err(|err| ApiError {
                message: format!("{name}: {}", err.message),
                ..err
            })?;
            staging.add(&photo.id, &processed)?;
            (photo.width, photo.height) = (processed.width, processed.height);
        }
        Ok(Self {
            car: manifest.car,
            parts,
            custom_parts,
            pins,
            photos,
            events,
            purchases,
            staging,
        })
    }

    fn replace_all(self, conn: &mut Connection, data_dir: &Path) -> ApiResult<Value> {
        let tx = conn.transaction()?;
        let mut obsolete: Vec<String> = photos::all(&tx)?
            .into_iter()
            .map(|photo| photo.id)
            .collect();
        tx.execute_batch(
            "DELETE FROM part_states; DELETE FROM custom_parts; DELETE FROM events;
             DELETE FROM pins; DELETE FROM photos; DELETE FROM purchases;",
        )?;
        car::store(&tx, &self.car)?;
        for (id, state) in &self.parts {
            parts::store(&tx, id, state)?;
        }
        for part in &self.custom_parts {
            custom_parts::restore(&tx, part)?;
        }
        for pin in &self.pins {
            pins::store(&tx, pin)?;
        }
        for event in &self.events {
            events::store(&tx, event)?;
        }
        for purchase in &self.purchases {
            purchases::store(&tx, purchase)?;
        }
        for photo in &self.photos {
            photos::insert(&tx, photo)?;
        }
        self.staging.publish(data_dir, &self.photos)?;
        tx.commit()?;

        let kept: HashSet<_> = self.photos.iter().map(|photo| &photo.id).collect();
        obsolete.retain(|id| !kept.contains(id));
        photos::remove_files(data_dir, &obsolete);
        Ok(json!({
            "parts": self.parts.len(),
            "custom_parts": self.custom_parts.len(),
            "pins": self.pins.len(),
            "photos": self.photos.len(),
            "events": self.events.len(),
            "purchases": self.purchases.len(),
        }))
    }
}

/// Entry names are never used as paths, but an archive with hostile ones was not
/// made by this app and is refused as a whole.
fn check_entries(zip: &mut ZipArchive<File>) -> ApiResult<()> {
    if zip.len() > MAX_ENTRIES {
        return Err(ApiError::bad_request("the archive has too many entries"));
    }
    for index in 0..zip.len() {
        let entry = zip.by_index_raw(index).map_err(corrupt)?;
        let name = entry.name().map_err(corrupt)?;
        if entry.is_symlink() || !is_safe_name(&name) {
            return Err(ApiError::bad_request(format!(
                "unsafe entry in the archive: {name:?}"
            )));
        }
    }
    Ok(())
}

fn is_safe_name(name: &str) -> bool {
    !name.is_empty()
        && !name.starts_with('/')
        && !name.contains(['\\', ':', '\0'])
        && name.split('/').all(|part| part != "..")
}

fn corrupt(err: impl std::fmt::Display) -> ApiError {
    ApiError::bad_request(format!("corrupt archive: {err}"))
}

/// Trusts the bytes that come out, not the sizes the archive declares.
fn read_entry(
    zip: &mut ZipArchive<File>,
    name: &str,
    max: u64,
    budget: &mut u64,
) -> ApiResult<Vec<u8>> {
    let entry = zip
        .by_name(name)
        .map_err(|err| ApiError::bad_request(format!("{name}: {err}")))?;
    let limit = max.min(*budget);
    let mut content = Vec::new();
    entry
        .take(limit + 1)
        .read_to_end(&mut content)
        .map_err(corrupt)?;
    let size = content.len() as u64;
    if size > limit {
        return Err(ApiError::too_large(format!("{name} is too large")));
    }
    *budget -= size;
    Ok(content)
}

fn unique<T, K>(items: Vec<Object>, key: impl Fn(&T) -> K) -> ApiResult<Vec<T>>
where
    T: DeserializeOwned + Validate,
    K: std::hash::Hash + Eq,
{
    let mut seen = HashSet::new();
    items
        .into_iter()
        .map(|fields| {
            let item = input::parse(fields)?;
            if seen.insert(key(&item)) {
                Ok(item)
            } else {
                Err(ApiError::bad_request("the backup contains duplicate ids"))
            }
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::is_safe_name;

    #[test]
    fn entry_names() {
        assert!(is_safe_name("backup.json"));
        assert!(is_safe_name("photos/0011223344556677.jpg"));
        for bad in [
            "",
            "/etc/passwd",
            "../x",
            "photos/../../x",
            "a\\..\\b",
            "C:/x",
        ] {
            assert!(!is_safe_name(bad), "{bad}");
        }
    }
}
