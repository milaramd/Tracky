use std::{fs, io, path::PathBuf, sync::Arc};

use anyhow::Context;
use axum::{
    Json, Router,
    extract::{DefaultBodyLimit, State},
    middleware::{from_fn, from_fn_with_state},
    routing::{get, patch, post, put},
};
use serde_json::{Value, json};
use tokio::sync::Semaphore;
use tower_http::compression::{
    CompressionLayer, Predicate,
    predicate::{DefaultPredicate, NotForContentType},
};

use crate::{
    assets,
    auth::{self, Auth},
    backup, car,
    catalog::Catalog,
    config::{Config, EbayConfig},
    custom_parts,
    db::Db,
    ebay::{self, Ebay},
    error::{ApiError, ApiResult},
    events, look, overview, parts, photos, pins, prefs, purchases, purchases_csv,
    quota::{self, Quota},
    security,
    seed::{self, Seed},
    shopping_view, tune,
};

pub const JSON_LIMIT: usize = 256 * 1024;

pub struct App {
    pub db: Db,
    pub catalog: Arc<Catalog>,
    pub auth: Option<Auth>,
    pub ebay: Ebay,
    pub data_dir: PathBuf,
    /// One decode at a time: a large photo needs a few hundred MB while in flight.
    pub imaging: Arc<Semaphore>,
    pub quota: Option<Quota>,
}

pub type Shared = Arc<App>;

impl App {
    /// One car in its own folder, without a login.
    pub fn open(
        data_dir: PathBuf,
        seed: &Seed,
        catalog: Arc<Catalog>,
        ebay: EbayConfig,
    ) -> anyhow::Result<Self> {
        for dir in [photos::PHOTOS_DIR, photos::THUMBS_DIR] {
            let dir = data_dir.join(dir);
            fs::create_dir_all(&dir).with_context(|| format!("cannot create {}", dir.display()))?;
        }
        Ok(Self {
            db: Db::open(&data_dir.join("e46.db"), seed)?,
            catalog,
            auth: None,
            ebay: Ebay::new(ebay),
            data_dir,
            imaging: Arc::new(Semaphore::new(1)),
            quota: None,
        })
    }

    /// Bytes left for new files. `replacing` when the photos of this car will go.
    pub fn room(&self, replacing: bool) -> io::Result<u64> {
        let Some(quota) = &self.quota else {
            return Ok(u64::MAX);
        };
        let mut used = quota::size_of(&quota.dir)?;
        if replacing {
            for dir in [photos::PHOTOS_DIR, photos::THUMBS_DIR] {
                used = used.saturating_sub(quota::size_of(&self.data_dir.join(dir))?);
            }
        }
        Ok(quota.max.saturating_sub(used))
    }
}

/// Local mode: one car, one owner.
pub fn build(config: Config) -> anyhow::Result<Router> {
    let data_dir = config.data_dir;
    fs::create_dir_all(&data_dir)
        .with_context(|| format!("cannot create {}", data_dir.display()))?;
    photos::remove_stale_staging(&data_dir)?;
    let seed = seed::load(&data_dir)?;
    let catalog = Arc::new(Catalog::load(&data_dir)?);
    let app = App {
        auth: config
            .password
            .map(|password| Auth::new(&password, config.secure_cookie)),
        ..App::open(data_dir, &seed, catalog, config.ebay)?
    };
    Ok(router(Arc::new(app)))
}

pub fn compress_when() -> impl Predicate {
    DefaultPredicate::new()
        .and(NotForContentType::const_new("font/"))
        .and(NotForContentType::const_new("application/zip"))
}

pub fn router(app: Shared) -> Router {
    Router::new()
        .route("/healthz", get(healthz))
        .route("/login", get(auth::login_page))
        .route("/api/login", post(auth::login))
        .route("/api/catalog", get(crate::catalog::get))
        .route("/api/state", get(overview::get))
        .route("/api/car", patch(car::update))
        .route("/api/parts/{*part_id}", put(parts::update))
        .route("/api/events", get(events::list).post(events::create))
        .route(
            "/api/events/{id}",
            patch(events::update).delete(events::delete),
        )
        .route(
            "/api/purchases",
            get(purchases::list).post(purchases::create),
        )
        .route(
            "/api/purchases/{id}",
            patch(purchases::update).delete(purchases::delete),
        )
        .route(
            "/api/purchases/import",
            post(purchases_csv::import).layer(DefaultBodyLimit::max(purchases_csv::MAX_FILE)),
        )
        .route("/api/purchases.csv", get(purchases_csv::export))
        .route("/api/prices", get(ebay::prices))
        .route(
            "/api/settings/ebay",
            get(ebay::settings).put(ebay::configure),
        )
        .route("/api/settings/shopping", put(shopping_view::save))
        .route("/api/settings/look", put(look::save))
        .route("/api/settings/tune", put(tune::save))
        .route("/api/settings/prefs", put(prefs::save))
        .route("/api/custom-parts", post(custom_parts::create))
        .route(
            "/api/custom-parts/{*id}",
            patch(custom_parts::update).delete(custom_parts::delete),
        )
        .route("/api/pins", post(pins::create))
        .route("/api/pins/{id}", patch(pins::update).delete(pins::delete))
        .route(
            "/api/photos",
            post(photos::upload).layer(DefaultBodyLimit::max(photos::MAX_REQUEST)),
        )
        .route(
            "/api/photos/{id}",
            patch(photos::update).delete(photos::delete),
        )
        .route("/photos/{file}", get(photos::full))
        .route("/thumbs/{file}", get(photos::thumb))
        .route("/api/export", get(backup::export))
        .route(
            "/api/import",
            // The handler enforces its own, much larger, limit while streaming to disk.
            post(backup::import).layer(DefaultBodyLimit::disable()),
        )
        .fallback(assets::serve)
        .method_not_allowed_fallback(method_not_allowed)
        .layer(DefaultBodyLimit::max(JSON_LIMIT))
        .layer(from_fn_with_state(app.clone(), auth::require_session))
        .layer(from_fn(security::check_origin))
        .layer(CompressionLayer::new().compress_when(compress_when()))
        .layer(from_fn(security::set_headers))
        .with_state(app)
}

async fn healthz(State(app): State<Shared>) -> ApiResult<Json<Value>> {
    app.db
        .call(|conn| Ok(conn.query_row("SELECT 1", [], |_| Ok(()))?))
        .await?;
    Ok(Json(json!({ "ok": true })))
}

pub async fn method_not_allowed() -> ApiError {
    ApiError::new(
        axum::http::StatusCode::METHOD_NOT_ALLOWED,
        "method not allowed",
    )
}
