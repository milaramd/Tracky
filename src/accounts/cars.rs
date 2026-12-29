//! `users/<user>/cars/<car>/`: every car is a complete data folder like the one of
//! local mode, with its own database, photos, settings and, if the owner has uploaded
//! some, model files and catalogue.

use std::{
    collections::{HashMap, HashSet},
    fs, io,
    os::unix::fs::PermissionsExt,
    path::{Path as FsPath, PathBuf},
    sync::{Arc, Mutex, MutexGuard, PoisonError},
    time::{Duration, Instant},
};

use anyhow::Context;
use axum::{Json, Router, extract::State, http::StatusCode};
use rusqlite::{Connection, OpenFlags};
use serde::Deserialize;
use serde_json::{Value, json};
use tokio::sync::{OnceCell, Semaphore};

use super::{Shared, login::User, model, people::Confirmation, store};
use crate::{
    app::{self, App},
    assets, car,
    catalog::Catalog,
    config::EbayConfig,
    error::{ApiError, ApiResult},
    input::{Body, Object, Path, Query},
    parts::PartStatus,
    photos,
    pins::PinStatus,
    quota::{self, Quota},
    seed::Seed,
};

const TRASH_PREFIX: &str = ".trash-";
const REQUESTS_AT_ONCE: usize = 16;
/// Two, and an account can use only one: a long restore does not stop the others. Each
/// may take a few hundred MB.
const DECODES_AT_ONCE: usize = 2;
/// In between, the size of what is written is added to the last measurement.
const MEASURE_EVERY: Duration = Duration::from_secs(30);
/// What the list of cars shows of each.
const SHOWN: [&str; 11] = [
    "model",
    "body",
    "built",
    "type_code",
    "engine",
    "gearbox",
    "steering",
    "vin",
    "vin7",
    "plate",
    "km",
];

pub struct Garages {
    dir: PathBuf,
    catalog: Arc<Catalog>,
    /// The car that `catalog` describes.
    described: Object,
    ebay: EbayConfig,
    /// Shared by everybody: decoding is what takes the memory.
    imaging: Arc<Semaphore>,
    quota: u64,
    open: Mutex<Open>,
}

#[derive(Default)]
struct Open {
    cars: HashMap<String, Arc<OnceCell<Router>>>,
    /// Cleared of leftovers since the start. Later on they may belong to a running upload.
    swept: HashSet<String>,
    /// Deleted: a request that was already on its way must not create them again.
    gone: HashSet<String>,
    accounts: HashMap<String, Arc<Account>>,
}

/// Limits for one account, over all its sessions.
pub struct Account {
    /// Photos, backups and models come one at a time, so that the quota holds.
    pub uploads: Arc<Semaphore>,
    /// A backup takes its size on disk again until it has been downloaded.
    pub exports: Arc<Semaphore>,
    /// Everything else: one account must not take all threads.
    pub requests: Arc<Semaphore>,
    used: Mutex<Option<(Instant, u64)>>,
}

/// The built-in catalogue describes one particular car. Everybody else gets the parts
/// without its serial number, build date and place in production.
fn neutral_catalog(data_dir: &FsPath) -> anyhow::Result<Catalog> {
    let json = assets::data_file(data_dir, "catalog.json")?.context("no catalog.json")?;
    let text = String::from_utf8(json)?.replace(", the month this car was built", "");
    let mut catalog: Value = serde_json::from_str(&text).context("invalid catalog.json")?;
    if let Some(car) = catalog.get_mut("car").and_then(Value::as_object_mut) {
        car.retain(|key, _| {
            !matches!(
                key.as_str(),
                "vin" | "vin7" | "built" | "production" | "plate"
            )
        });
    }
    Catalog::parse(serde_json::to_vec(&catalog)?).context("invalid catalog.json")
}

/// The part of a catalogue about the car itself.
#[derive(Deserialize)]
struct Described {
    #[serde(default)]
    car: Object,
}

/// What the owner recorded: about the car, parts to replace, open damage marks.
fn recorded(db: &FsPath) -> anyhow::Result<(Object, u32, u32)> {
    if !db.exists() {
        // Nobody has opened this car yet.
        return Ok(Default::default());
    }
    let conn = Connection::open_with_flags(
        db,
        OpenFlags::SQLITE_OPEN_READ_ONLY | OpenFlags::SQLITE_OPEN_NO_MUTEX,
    )?;
    conn.busy_timeout(Duration::from_secs(1))?;
    Ok((
        car::load(&conn)?,
        conn.query_row(
            "SELECT count(*) FROM part_states WHERE status = ?",
            [PartStatus::Todo],
            |row| row.get(0),
        )?,
        conn.query_row(
            "SELECT count(*) FROM pins WHERE status = ?",
            [PinStatus::Open],
            |row| row.get(0),
        )?,
    ))
}

impl Garages {
    pub fn new(data_dir: &FsPath, ebay: EbayConfig, quota: u64) -> anyhow::Result<Self> {
        let dir = data_dir.join("users");
        fs::create_dir_all(&dir).with_context(|| format!("cannot create {}", dir.display()))?;
        fs::set_permissions(&dir, fs::Permissions::from_mode(0o700))?;
        for entry in fs::read_dir(&dir)? {
            let entry = entry?;
            if entry
                .file_name()
                .to_string_lossy()
                .starts_with(TRASH_PREFIX)
            {
                fs::remove_dir_all(entry.path())?;
            }
        }
        let catalog = neutral_catalog(data_dir)?;
        Ok(Self {
            described: serde_json::from_slice::<Described>(catalog.json())?.car,
            catalog: Arc::new(catalog),
            dir,
            ebay,
            imaging: Arc::new(Semaphore::new(DECODES_AT_ONCE)),
            quota,
            open: Mutex::default(),
        })
    }

    fn lock(&self) -> MutexGuard<'_, Open> {
        self.open.lock().unwrap_or_else(PoisonError::into_inner)
    }

    fn car_dir(&self, user: &str, car: &str) -> PathBuf {
        self.dir.join(user).join("cars").join(car)
    }

    /// The ids come from accounts.db, never from a request.
    pub async fn open(self: &Arc<Self>, user: &str, car: &str) -> ApiResult<Router> {
        let (cell, sweep) = {
            let mut open = self.lock();
            if open.gone.contains(car) {
                return Err(ApiError::not_found("no such car"));
            }
            let cell = open.cars.entry(car.to_owned()).or_default().clone();
            (cell, open.swept.insert(car.to_owned()))
        };
        let router = cell
            .get_or_try_init(|| async {
                let garages = self.clone();
                let (user, dir) = (user.to_owned(), self.car_dir(user, car));
                tokio::task::spawn_blocking(move || garages.load(&user, dir, sweep)).await?
            })
            .await
            .map_err(|err: anyhow::Error| ApiError::from(err))?;
        Ok(router.clone())
    }

    fn load(&self, user: &str, dir: PathBuf, sweep: bool) -> anyhow::Result<Router> {
        fs::create_dir_all(&dir)?;
        if sweep {
            photos::remove_stale_staging(&dir)?;
        }
        let catalog = if dir.join("catalog.json").exists() {
            // A broken one must not lock the owner out of the page that replaces it.
            Catalog::load(&dir).map(Arc::new).unwrap_or_else(|err| {
                tracing::error!("{}: {err:#}", dir.display());
                self.catalog.clone()
            })
        } else {
            self.catalog.clone()
        };
        let app = App {
            imaging: self.imaging.clone(),
            quota: Some(Quota {
                dir: self.dir.join(user),
                max: self.quota,
            }),
            // Empty: seed.json holds the work list of one particular car.
            ..App::open(dir, &Seed::default(), catalog, self.ebay.clone())?
        };
        let app = Arc::new(app);
        Ok(app::router(app.clone()).merge(model::routes(app)))
    }

    /// For the list of cars, read from the files: an opened car stays in memory.
    fn summary(&self, user: &str, car: &store::Car) -> Value {
        let dir = self.car_dir(user, &car.id);
        let own = fs::read(dir.join("catalog.json"))
            .ok()
            .and_then(|json| serde_json::from_slice::<Described>(&json).ok());
        let mut info = own.map_or_else(|| self.described.clone(), |own| own.car);
        // One broken car must not hide the others.
        let (data, todo, damage) = recorded(&dir.join("e46.db")).unwrap_or_else(|err| {
            tracing::error!("{}: {err:#}", dir.display());
            Default::default()
        });
        info.extend(data);
        info.retain(|key, _| SHOWN.contains(&key.as_str()));
        json!({ "id": car.id, "name": car.name, "info": info, "todo": todo, "damage": damage })
    }

    /// The next request opens the car again, with whatever is in its folder by then.
    pub fn close(&self, car: &str) {
        self.lock().cars.remove(car);
    }

    fn forget(&self, car: &str) {
        let mut open = self.lock();
        open.cars.remove(car);
        open.gone.insert(car.to_owned());
    }

    pub fn account(&self, user: &str) -> Arc<Account> {
        self.lock()
            .accounts
            .entry(user.to_owned())
            .or_insert_with(|| {
                Arc::new(Account {
                    uploads: Arc::new(Semaphore::new(1)),
                    requests: Arc::new(Semaphore::new(REQUESTS_AT_ONCE)),
                    exports: Arc::new(Semaphore::new(2)),
                    used: Mutex::default(),
                })
            })
            .clone()
    }

    async fn measure(&self, user: &str) -> ApiResult<u64> {
        let dir = self.dir.join(user);
        Ok(tokio::task::spawn_blocking(move || quota::size_of(&dir)).await??)
    }

    pub async fn used(&self, user: &str) -> ApiResult<u64> {
        let size = self.measure(user).await?;
        self.account(user).set(Some((Instant::now(), size)));
        Ok(size)
    }

    /// For a write of up to `size` bytes.
    pub async fn check_quota(&self, user: &str, size: u64) -> ApiResult<()> {
        let account = self.account(user);
        let recent = account
            .get()
            .filter(|(measured, _)| measured.elapsed() < MEASURE_EVERY);
        let (measured, used) = match recent {
            Some(recent) => recent,
            None => (Instant::now(), self.measure(user).await?),
        };
        if used >= self.quota {
            account.set(None);
            return Err(full(self.quota));
        }
        account.set(Some((measured, used + size)));
        Ok(())
    }

    /// Moved out of the way first: the name is free at once, and what a crash leaves
    /// behind is removed on the next start.
    async fn remove(&self, dir: PathBuf, id: &str) -> ApiResult<()> {
        let trash = self.dir.join(format!("{TRASH_PREFIX}{id}"));
        tokio::task::spawn_blocking(move || match fs::rename(&dir, &trash) {
            Err(err) if err.kind() == io::ErrorKind::NotFound => Ok(()),
            Err(err) => Err(err),
            Ok(()) => fs::remove_dir_all(&trash),
        })
        .await??;
        Ok(())
    }

    pub async fn remove_user(&self, user: &str, cars: &[store::Car]) -> ApiResult<()> {
        for car in cars {
            self.forget(&car.id);
        }
        self.remove(self.dir.join(user), user).await?;
        self.lock().accounts.remove(user);
        Ok(())
    }
}

pub fn full(quota: u64) -> ApiError {
    ApiError::new(
        StatusCode::INSUFFICIENT_STORAGE,
        format!(
            "your storage of {} is full: delete photos or a model first",
            quota::megabytes(quota)
        ),
    )
}

impl Account {
    fn get(&self) -> Option<(Instant, u64)> {
        *self.used.lock().unwrap_or_else(PoisonError::into_inner)
    }

    fn set(&self, used: Option<(Instant, u64)>) {
        *self.used.lock().unwrap_or_else(PoisonError::into_inner) = used;
    }

    /// Measures again before the next write.
    pub fn changed(&self) {
        self.set(None);
    }
}

pub async fn account(State(server): State<Shared>, user: User) -> ApiResult<Json<Value>> {
    let id = user.id.clone();
    let (cars, since, has_password, connected): (Vec<_>, String, bool, bool) = server
        .db
        .call(move |conn| {
            let (since, has_password, connected) = conn.query_row(
                "SELECT created_at, password IS NOT NULL, google IS NOT NULL FROM users WHERE id = ?",
                [&id],
                |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)),
            )?;
            Ok((store::cars(conn, &id)?, since, has_password, connected))
        })
        .await?;
    let (garages, id) = (server.garages.clone(), user.id.clone());
    let cars: Vec<Value> = tokio::task::spawn_blocking(move || {
        cars.iter().map(|car| garages.summary(&id, car)).collect()
    })
    .await?;
    let model = model::info(server.garages.car_dir(&user.id, &user.car.id)).await?;
    Ok(Json(json!({
        "name": user.name,
        "admin": user.admin,
        "since": since,
        "has_password": has_password,
        // null: this server does not offer it.
        "google": server.settings.google.as_ref().map(|_| connected),
        "cars": cars,
        "car": user.car.id,
        "max_cars": store::MAX_CARS,
        "used": server.garages.used(&user.id).await?,
        "quota": server.settings.quota,
        "model": model,
    })))
}

fn missing() -> ApiError {
    ApiError::not_found("no such car")
}

pub async fn create(
    State(server): State<Shared>,
    user: User,
    Body(body): Body,
) -> ApiResult<(StatusCode, Json<Value>)> {
    let name = store::car_name(super::login::text(&body, "name")?)?;
    server
        .db
        .call(move |conn| {
            let tx = conn.transaction()?;
            if store::cars(&tx, &user.id)?.len() >= store::MAX_CARS {
                return Err(ApiError::bad_request(format!(
                    "an account has at most {} cars",
                    store::MAX_CARS
                )));
            }
            let id = store::create_car(&tx, &user.id, &name)?;
            tx.commit()?;
            Ok((StatusCode::CREATED, Json(json!({ "id": id, "name": name }))))
        })
        .await
}

pub async fn rename(
    State(server): State<Shared>,
    user: User,
    Path(id): Path<String>,
    Body(body): Body,
) -> ApiResult<Json<Value>> {
    let name = store::car_name(super::login::text(&body, "name")?)?;
    server
        .db
        .call(move |conn| {
            match conn.execute(
                "UPDATE cars SET name = ? WHERE id = ? AND user_id = ?",
                [&name, &id, &user.id],
            )? {
                0 => Err(missing()),
                _ => Ok(Json(json!({ "id": id, "name": name }))),
            }
        })
        .await
}

/// For this session only: another device keeps the car it shows.
pub async fn open(
    State(server): State<Shared>,
    user: User,
    Path(id): Path<String>,
) -> ApiResult<Json<Value>> {
    let owner = user.id.clone();
    let car = server
        .db
        .call(move |conn| {
            store::cars(conn, &owner)?
                .into_iter()
                .find(|car| car.id == id)
                .ok_or_else(missing)
        })
        .await?;
    user.open_car(&server, car.id.clone()).await?;
    Ok(Json(json!(car)))
}

/// With its photos and history. `confirm` is the name of the car.
pub async fn delete(
    State(server): State<Shared>,
    user: User,
    Path(id): Path<String>,
    Query(query): Query<Confirmation>,
) -> ApiResult<StatusCode> {
    let (owner, car) = (user.id.clone(), id.clone());
    server
        .db
        .call(move |conn| {
            let tx = conn.transaction()?;
            let cars = store::cars(&tx, &owner)?;
            let name = &cars.iter().find(|c| c.id == car).ok_or_else(missing)?.name;
            if cars.len() == 1 {
                return Err(ApiError::bad_request(
                    "this is your only car: add another one first",
                ));
            }
            if query.confirm.as_ref() != Some(name) {
                return Err(ApiError::bad_request(
                    "deleting removes everything about the car, add ?confirm=<its name>",
                ));
            }
            tx.execute("DELETE FROM cars WHERE id = ?", [&car])?;
            tx.commit()?;
            Ok(())
        })
        .await?;
    server.garages.forget(&id);
    let dir = server.garages.car_dir(&user.id, &id);
    server.garages.remove(dir, &id).await?;
    server.garages.account(&user.id).changed();
    Ok(StatusCode::NO_CONTENT)
}

#[cfg(test)]
mod tests {
    use super::*;

    /// What identifies the car in data/ has to stay out of other accounts.
    #[test]
    fn the_shared_catalogue_is_anonymous() {
        let dir = tempfile::tempdir().unwrap();
        let own = assets::data_file(dir.path(), "catalog.json")
            .unwrap()
            .unwrap();
        let mut own: Value = serde_json::from_slice(&own).unwrap();
        own["car"]["vin7"] = "XY12345".into();
        own["car"]["vin"] = "WBAAM11050XY12345".into();
        own["car"]["production"] = serde_json::json!({"total_no": 1});
        fs::write(dir.path().join("catalog.json"), own.to_string()).unwrap();
        let neutral = neutral_catalog(dir.path()).unwrap();
        let text = std::str::from_utf8(neutral.json()).unwrap();
        for private in ["XY12345", "this car was built"] {
            assert!(!text.contains(private), "{private}");
        }
        let neutral: Value = serde_json::from_str(text).unwrap();
        assert_eq!(neutral["car"]["type_code"], own["car"]["type_code"]);
        for key in ["vin", "vin7", "built", "production"] {
            assert!(neutral["car"].get(key).is_none(), "{key}");
        }
        assert_eq!(
            neutral["categories"].as_array().unwrap().len(),
            own["categories"].as_array().unwrap().len()
        );
    }
}
