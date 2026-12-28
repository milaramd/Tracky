use std::{
    cell::Cell,
    fs::{self, File},
    io::{self, Write},
    path::{Path as FsPath, PathBuf},
};

use axum::{
    Json,
    extract::{
        Multipart, State,
        multipart::{Field, MultipartError},
    },
    http::{StatusCode, header},
    response::{IntoResponse, Response},
};
use chrono::NaiveDate;
use rusqlite::{Connection, OptionalExtension, Row, named_params, params};
use serde::{Deserialize, Deserializer, Serialize, de};
use tempfile::TempDir;

use crate::{
    app::{App, Shared},
    db::{now, text_enum},
    error::{ApiError, ApiResult},
    imaging::{self, Processed},
    input::{self, Body, Object, Path, Validate},
    parts, pins,
};

pub const PHOTOS_DIR: &str = "photos";
pub const THUMBS_DIR: &str = "thumbs";
pub const STAGING_PREFIX: &str = ".staging-";

pub const MAX_FILE: usize = 40 * 1024 * 1024;
pub const MAX_REQUEST: usize = 512 * 1024 * 1024;
const MAX_FILES: usize = 50;
const MAX_TEXT_FIELD: usize = 16 * 1024;

text_enum!(TargetType {
    Car = "car",
    Zone = "zone",
    Part = "part",
    Pin = "pin",
});

#[derive(Clone, Serialize, Deserialize)]
pub struct PhotoData {
    pub target_type: TargetType,
    #[serde(default, deserialize_with = "text_or_number")]
    pub target_id: Option<String>,
    #[serde(default)]
    pub caption: String,
    #[serde(default, deserialize_with = "input::blank_date")]
    pub taken_on: Option<NaiveDate>,
}

/// The id is random, never reused: photos are served as immutable, and a restored
/// backup must not collide with what a browser has cached.
#[derive(Clone, Serialize, Deserialize)]
pub struct Photo {
    pub id: String,
    #[serde(flatten)]
    pub data: PhotoData,
    pub width: u32,
    pub height: u32,
    pub created_at: String,
}

/// Pin ids are numbers everywhere else in the API.
fn text_or_number<'de, D: Deserializer<'de>>(de: D) -> Result<Option<String>, D::Error> {
    match serde_json::Value::deserialize(de)? {
        serde_json::Value::Null => Ok(None),
        serde_json::Value::String(text) => Ok(Some(text)),
        serde_json::Value::Number(number) => Ok(Some(number.to_string())),
        _ => Err(de::Error::custom("target_id must be a string or a number")),
    }
}

impl Validate for PhotoData {
    fn validate(&mut self) -> Result<(), String> {
        input::optional_text("target_id", &mut self.target_id, 100)?;
        input::text("caption", &mut self.caption, 1000)?;
        input::optional_date("taken_on", self.taken_on)?;
        match (self.target_type, &self.target_id) {
            (TargetType::Car, _) => self.target_id = None,
            (_, None) => return Err("target_id is required".into()),
            (TargetType::Zone, Some(_)) => {}
            (TargetType::Part, Some(id)) => parts::valid_id(id)?,
            (TargetType::Pin, Some(id)) => {
                let id: i64 = id.parse().map_err(|_| format!("invalid pin id {id:?}"))?;
                input::row_id(id)?;
                self.target_id = Some(id.to_string());
            }
        }
        Ok(())
    }
}

impl Validate for Photo {
    fn validate(&mut self) -> Result<(), String> {
        if !valid_id(&self.id) {
            return Err(format!("invalid photo id {:?}", self.id));
        }
        input::required_text("created_at", &mut self.created_at, 40)?;
        self.data.validate()
    }
}

/// Ids double as file names, so nothing but lower-case hex gets through.
fn valid_id(id: &str) -> bool {
    id.len() == 16 && id.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f'))
}

fn new_id() -> ApiResult<String> {
    let mut id = [0; 8];
    getrandom::fill(&mut id)?;
    Ok(hex::encode(id))
}

pub fn file_name(id: &str) -> String {
    format!("{id}.jpg")
}

fn ensure_target(conn: &Connection, app: &App, data: &PhotoData) -> ApiResult<()> {
    let id = data.target_id.as_deref().unwrap_or_default();
    match data.target_type {
        TargetType::Car | TargetType::Zone => Ok(()),
        TargetType::Part => parts::ensure_exists(conn, &app.catalog, id),
        TargetType::Pin if pins::exists(conn, id.parse()?)? => Ok(()),
        TargetType::Pin => Err(ApiError::not_found("no such pin")),
    }
}

fn from_row(row: &Row) -> rusqlite::Result<Photo> {
    Ok(Photo {
        id: row.get("id")?,
        data: PhotoData {
            target_type: row.get("target_type")?,
            target_id: row.get("target_id")?,
            caption: row.get("caption")?,
            taken_on: row.get("taken_on")?,
        },
        width: row.get("width")?,
        height: row.get("height")?,
        created_at: row.get("created_at")?,
    })
}

/// Oldest first.
pub fn all(conn: &Connection) -> rusqlite::Result<Vec<Photo>> {
    conn.prepare("SELECT * FROM photos ORDER BY created_at, rowid")?
        .query_map([], from_row)?
        .collect()
}

fn load(conn: &Connection, id: &str) -> ApiResult<Photo> {
    conn.query_row("SELECT * FROM photos WHERE id = ?", [id], from_row)
        .optional()?
        .ok_or_else(|| ApiError::not_found("no such photo"))
}

pub fn insert(conn: &Connection, photo: &Photo) -> rusqlite::Result<()> {
    conn.execute(
        "INSERT INTO photos
            (id, target_type, target_id, caption, taken_on, width, height, created_at)
         VALUES
            (:id, :target_type, :target_id, :caption, :taken_on, :width, :height, :created_at)",
        named_params! {
            ":id": photo.id,
            ":target_type": photo.data.target_type,
            ":target_id": photo.data.target_id,
            ":caption": photo.data.caption,
            ":taken_on": photo.data.taken_on,
            ":width": photo.width,
            ":height": photo.height,
            ":created_at": photo.created_at,
        },
    )?;
    Ok(())
}

/// Returns the ids whose files have to go once the transaction is committed.
pub fn delete_for_target(
    conn: &Connection,
    target_type: TargetType,
    target_id: &str,
) -> rusqlite::Result<Vec<String>> {
    conn.prepare("DELETE FROM photos WHERE target_type = ? AND target_id = ? RETURNING id")?
        .query_map(params![target_type, target_id], |row| row.get(0))?
        .collect()
}

pub fn remove_files(data_dir: &FsPath, ids: &[String]) {
    for id in ids {
        for dir in [PHOTOS_DIR, THUMBS_DIR] {
            let path = data_dir.join(dir).join(file_name(id));
            match fs::remove_file(&path) {
                Err(err) if err.kind() != io::ErrorKind::NotFound => {
                    tracing::warn!("cannot remove {}: {err}", path.display());
                }
                _ => {}
            }
        }
    }
}

/// Processed files waiting for their database rows. Lives in the data directory so
/// that publishing is a rename; removed on drop.
pub struct Staging {
    dir: TempDir,
    /// Bytes that may still be added.
    room: Cell<u64>,
}

impl Staging {
    pub fn new(data_dir: &FsPath, room: u64) -> io::Result<Self> {
        let dir = tempfile::Builder::new()
            .prefix(STAGING_PREFIX)
            .tempdir_in(data_dir)?;
        for sub in [PHOTOS_DIR, THUMBS_DIR] {
            fs::create_dir(dir.path().join(sub))?;
        }
        Ok(Self {
            dir,
            room: Cell::new(room),
        })
    }

    pub fn path(&self) -> &FsPath {
        self.dir.path()
    }

    pub fn add(&self, id: &str, processed: &Processed) -> ApiResult<()> {
        let size = (processed.full.len() + processed.thumb.len()) as u64;
        let left = self.room.get().checked_sub(size).ok_or_else(|| {
            ApiError::new(
                StatusCode::INSUFFICIENT_STORAGE,
                "there is not enough storage left for these photos",
            )
        })?;
        self.room.set(left);
        for (dir, content) in [
            (PHOTOS_DIR, &processed.full),
            (THUMBS_DIR, &processed.thumb),
        ] {
            let mut file = File::create(self.path().join(dir).join(file_name(id)))?;
            file.write_all(content)?;
            file.sync_all()?;
        }
        Ok(())
    }

    /// Moves the files in place. Call right before committing the rows: a crash in
    /// between leaves an unused file rather than a photo without one.
    pub fn publish(&self, data_dir: &FsPath, photos: &[Photo]) -> io::Result<()> {
        for photo in photos {
            for dir in [PHOTOS_DIR, THUMBS_DIR] {
                let name = file_name(&photo.id);
                fs::rename(
                    self.path().join(dir).join(&name),
                    data_dir.join(dir).join(&name),
                )?;
            }
        }
        Ok(())
    }
}

/// Clears what a crash in the middle of an upload or import left behind.
pub fn remove_stale_staging(data_dir: &FsPath) -> io::Result<()> {
    for entry in fs::read_dir(data_dir)? {
        let entry = entry?;
        if entry
            .file_name()
            .to_string_lossy()
            .starts_with(STAGING_PREFIX)
        {
            fs::remove_dir_all(entry.path())?;
        }
    }
    Ok(())
}

pub fn multipart_error(err: MultipartError) -> ApiError {
    ApiError::new(err.status(), err.body_text())
}

async fn read_field(mut field: Field<'_>, max: usize) -> ApiResult<Vec<u8>> {
    let mut content = Vec::new();
    while let Some(chunk) = field.chunk().await.map_err(multipart_error)? {
        if content.len() + chunk.len() > max {
            let message = format!(
                "{} is larger than {} KB",
                field.file_name().or(field.name()).unwrap_or("a field"),
                max / 1024
            );
            return Err(ApiError::too_large(message));
        }
        content.extend_from_slice(&chunk);
    }
    Ok(content)
}

pub async fn upload(
    State(app): State<Shared>,
    mut multipart: Multipart,
) -> ApiResult<(StatusCode, Json<Vec<Photo>>)> {
    let staging = Staging::new(&app.data_dir, app.room(false)?)?;
    let mut fields = Object::new();
    let mut files = Vec::new();

    while let Some(field) = multipart.next_field().await.map_err(multipart_error)? {
        let name = field.name().unwrap_or_default().to_owned();
        match name.as_str() {
            "file" => {
                if files.len() == MAX_FILES {
                    return Err(ApiError::too_large(format!(
                        "at most {MAX_FILES} photos per upload"
                    )));
                }
                let content = read_field(field, MAX_FILE).await?;
                let _permit = app.imaging.acquire().await?;
                let processed =
                    tokio::task::spawn_blocking(move || imaging::process(&content)).await??;
                let id = new_id()?;
                staging.add(&id, &processed)?;
                files.push((id, processed.width, processed.height, processed.taken_on));
            }
            "target_type" | "target_id" | "caption" | "taken_on" => {
                let content = read_field(field, MAX_TEXT_FIELD).await?;
                let text = String::from_utf8(content)
                    .map_err(|_| ApiError::bad_request(format!("{name} is not valid UTF-8")))?;
                fields.insert(name, text.into());
            }
            _ => {}
        }
    }
    if files.is_empty() {
        return Err(ApiError::bad_request("no file in the upload"));
    }

    let data: PhotoData = input::parse(fields)?;
    let created_at = now();
    let photos: Vec<Photo> = files
        .into_iter()
        .map(|(id, width, height, exif_date)| Photo {
            id,
            data: PhotoData {
                taken_on: data.taken_on.or(exif_date),
                ..data.clone()
            },
            width,
            height,
            created_at: created_at.clone(),
        })
        .collect();

    let shared = app.clone();
    app.db
        .call(move |conn| {
            let tx = conn.transaction()?;
            ensure_target(&tx, &shared, &data)?;
            for photo in &photos {
                insert(&tx, photo)?;
            }
            staging.publish(&shared.data_dir, &photos)?;
            tx.commit()?;
            Ok((StatusCode::CREATED, Json(photos)))
        })
        .await
}

pub async fn update(
    State(app): State<Shared>,
    Path(id): Path<String>,
    Body(patch): Body,
) -> ApiResult<Json<Photo>> {
    let shared = app.clone();
    app.db
        .call(move |conn| {
            let tx = conn.transaction()?;
            let mut photo = load(&tx, &id)?;
            photo.data = input::merge(&photo.data, patch)?;
            ensure_target(&tx, &shared, &photo.data)?;
            tx.execute(
                "UPDATE photos SET target_type = ?, target_id = ?, caption = ?, taken_on = ?
                 WHERE id = ?",
                params![
                    photo.data.target_type,
                    photo.data.target_id,
                    photo.data.caption,
                    photo.data.taken_on,
                    id
                ],
            )?;
            tx.commit()?;
            Ok(Json(photo))
        })
        .await
}

pub async fn delete(State(app): State<Shared>, Path(id): Path<String>) -> ApiResult<StatusCode> {
    let shared = app.clone();
    app.db
        .call(move |conn| {
            load(conn, &id)?;
            conn.execute("DELETE FROM photos WHERE id = ?", [&id])?;
            remove_files(&shared.data_dir, &[id]);
            Ok(StatusCode::NO_CONTENT)
        })
        .await
}

pub async fn full(State(app): State<Shared>, Path(file): Path<String>) -> ApiResult<Response> {
    serve(app.data_dir.join(PHOTOS_DIR), &file).await
}

pub async fn thumb(State(app): State<Shared>, Path(file): Path<String>) -> ApiResult<Response> {
    serve(app.data_dir.join(THUMBS_DIR), &file).await
}

async fn serve(dir: PathBuf, file: &str) -> ApiResult<Response> {
    let missing = || ApiError::not_found("no such photo");
    if !file.strip_suffix(".jpg").is_some_and(valid_id) {
        return Err(missing());
    }
    let content = match tokio::fs::read(dir.join(file)).await {
        Err(err) if err.kind() == io::ErrorKind::NotFound => return Err(missing()),
        content => content?,
    };
    let headers = [
        (header::CONTENT_TYPE, "image/jpeg"),
        (
            header::CACHE_CONTROL,
            "private, max-age=31536000, immutable",
        ),
    ];
    Ok((headers, content).into_response())
}
