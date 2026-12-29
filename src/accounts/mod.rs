//! Server mode (`E46_USERS=1`): several people, each with their own cars. Every car is
//! an `App` of its own with its own router, exactly as in local mode. The gateway finds
//! out whose request it is and hands it to that router, so the handlers of a car never
//! see, and cannot reach, anything of another one.

use std::sync::{Arc, Mutex, PoisonError};

use anyhow::{Context, bail};
use axum::{
    Json, Router,
    body::Body,
    extract::{DefaultBodyLimit, FromRequestParts, Request, State},
    http::{HeaderMap, HeaderValue, Method, StatusCode, header},
    middleware::{Next, from_fn, from_fn_with_state},
    response::{IntoResponse, Redirect, Response},
    routing::{delete, get, patch, post, put},
};
use futures_util::StreamExt;
use serde_json::{Value, json};
use tower::ServiceExt;
use tower_http::compression::CompressionLayer;

use crate::{
    app::{JSON_LIMIT, compress_when, method_not_allowed},
    assets,
    auth::wants_page,
    config::{Config, flag, var},
    db::Db,
    error::{ApiError, ApiResult},
    security,
};

mod address;
mod cars;
pub mod cli;
mod google;
mod login;
mod model;
mod people;
mod store;

pub use address::Proxies;
use cars::Garages;
pub use google::Google;
use login::{Passwords, Throttle, User};

const DEFAULT_QUOTA_MB: u64 = 2048;
/// Sent by the page with every call: the car it was opened with.
const CAR_HEADER: &str = "x-e46-car";
/// What the pages for logging in are made of.
const PUBLIC_FILES: [&str; 4] = ["style.css", "icon.svg", "enter.js", "manifest.webmanifest"];
/// Bodies with files. All others are small.
const UPLOADS: [&str; 3] = ["/api/photos", "/api/import", "/api/model"];
/// Around the files in a form.
const FORM_OVERHEAD: u64 = 64 * 1024;

pub struct Settings {
    pub secure_cookie: bool,
    /// `https://car.example`, without a slash at the end.
    pub url: Option<String>,
    pub proxies: Proxies,
    /// Bytes per account.
    pub quota: u64,
    /// Accounts for everybody, not only for the invited.
    pub signup: bool,
    pub google: Option<Google>,
}

impl Default for Settings {
    fn default() -> Self {
        Self {
            secure_cookie: true,
            url: None,
            proxies: Proxies::default(),
            quota: DEFAULT_QUOTA_MB * 1024 * 1024,
            signup: false,
            google: None,
        }
    }
}

impl Settings {
    /// `None` in local mode.
    pub fn from_env() -> anyhow::Result<Option<Self>> {
        if !flag("E46_USERS")? {
            return Ok(None);
        }
        if var("E46_PASSWORD")?.is_some() {
            bail!("with E46_USERS=1 everybody has their own password: remove E46_PASSWORD");
        }
        let defaults = Self::default();
        let url = var("E46_URL")?.map(|url| url.trim_end_matches('/').to_owned());
        if let Some(url) = &url
            && !security::is_origin(url)
        {
            bail!("E46_URL must look like https://car.example, got {url:?}");
        }
        let quota = match var("E46_QUOTA_MB")? {
            Some(mb) => mb
                .parse::<u32>()
                .ok()
                .filter(|mb| *mb > 0)
                .map(|mb| u64::from(mb) * 1024 * 1024)
                .with_context(|| format!("E46_QUOTA_MB must be a number, got {mb:?}"))?,
            None => defaults.quota,
        };
        let google = match (var("E46_GOOGLE_ID")?, var("E46_GOOGLE_SECRET")?) {
            (Some(id), Some(secret)) if url.is_some() => Some(Google::new(id, secret)),
            (Some(_), Some(_)) => bail!("E46_GOOGLE_ID needs E46_URL: Google sends people there"),
            (None, None) => None,
            _ => bail!("set both E46_GOOGLE_ID and E46_GOOGLE_SECRET, or neither"),
        };
        Ok(Some(Self {
            secure_cookie: match var("E46_SECURE_COOKIE")? {
                Some(_) => flag("E46_SECURE_COOKIE")?,
                None => defaults.secure_cookie,
            },
            url,
            proxies: Proxies::parse(&var("E46_TRUSTED_PROXIES")?.unwrap_or_default())
                .context("E46_TRUSTED_PROXIES")?,
            quota,
            signup: flag("E46_SIGNUP")?,
            google,
        }))
    }
}

pub struct Server {
    db: Db,
    garages: Arc<Garages>,
    passwords: Passwords,
    throttle: Throttle,
    settings: Settings,
    /// Until there is an account.
    setup: Mutex<Option<String>>,
}

type Shared = Arc<Server>;

/// The router, and the setup code if there is no account yet.
pub fn build(config: Config, settings: Settings) -> anyhow::Result<(Router, Option<String>)> {
    let data_dir = config.data_dir;
    std::fs::create_dir_all(&data_dir)
        .with_context(|| format!("cannot create {}", data_dir.display()))?;
    if data_dir.join("e46.db").exists() {
        tracing::warn!(
            "{} also holds data of local mode. It is not used here: to move it, start without \
             E46_USERS, download a backup and restore it into an account",
            data_dir.display()
        );
    }
    let db = store::open(&data_dir)?;
    let setup = if has_users(&db)? {
        None
    } else {
        Some(setup_code()?)
    };
    let server = Arc::new(Server {
        db,
        garages: Arc::new(Garages::new(&data_dir, config.ebay, settings.quota)?),
        passwords: Passwords::new()?,
        throttle: Throttle::default(),
        settings,
        setup: Mutex::new(setup.clone()),
    });
    Ok((router(server), setup))
}

fn has_users(db: &Db) -> anyhow::Result<bool> {
    let conn = db.0.lock().unwrap_or_else(PoisonError::into_inner);
    Ok(store::has_users(&conn)?)
}

/// 80 random bits, without letters that look like digits.
fn setup_code() -> anyhow::Result<String> {
    const ALPHABET: &[u8; 32] = b"0123456789ABCDEFGHJKMNPQRSTVWXYZ";
    let mut random = [0; 16];
    getrandom::fill(&mut random)?;
    let code: Vec<char> = random
        .iter()
        .map(|byte| char::from(ALPHABET[usize::from(byte % 32)]))
        .collect();
    Ok(code
        .chunks(4)
        .map(|group| group.iter().collect::<String>())
        .collect::<Vec<_>>()
        .join("-"))
}

impl Server {
    /// The prefix keeps other sites under the same domain from setting it.
    fn cookie_name(&self) -> &'static str {
        if self.settings.secure_cookie {
            "__Host-e46_session"
        } else {
            "e46_session"
        }
    }

    fn set_cookie(&self, name: &str, token: &str, seconds: i64) -> String {
        let secure = if self.settings.secure_cookie {
            "; Secure"
        } else {
            ""
        };
        format!("{name}={token}; Path=/; Max-Age={seconds}; HttpOnly; SameSite=Lax{secure}")
    }

    fn setup_code(&self) -> Option<String> {
        self.setup
            .lock()
            .unwrap_or_else(PoisonError::into_inner)
            .clone()
    }

    fn setup_done(&self) {
        *self.setup.lock().unwrap_or_else(PoisonError::into_inner) = None;
    }

    /// `url` only if the server knows its own; the page uses its address otherwise.
    fn link(&self, path: &str) -> Value {
        let url = self.settings.url.as_ref().map(|url| format!("{url}{path}"));
        json!({ "path": path, "url": url })
    }
}

fn router(server: Shared) -> Router {
    Router::new()
        .route("/healthz", get(healthz))
        .route("/login", get(login_page))
        .route("/register", get(login_page))
        .route("/google", get(link_page))
        .route("/setup", get(setup_page))
        .route("/invite", get(link_page))
        .route("/reset", get(link_page))
        .route("/api/login", get(login::options).post(login::login))
        .route("/api/register", post(login::register))
        .route("/api/google/start", get(google::start))
        .route("/api/google/callback", get(google::callback))
        .route("/api/setup", post(login::setup))
        .route("/api/links/open", post(login::open_link))
        .route("/api/links/use", post(login::use_link))
        .route("/api/logout", post(login::logout))
        .route("/api/logout-everywhere", post(login::logout_everywhere))
        .route("/api/account", get(cars::account))
        .route("/api/account/password", put(login::change_password))
        .route("/api/account/google", delete(google::disconnect))
        .route("/api/cars", post(cars::create))
        .route("/api/cars/{id}", patch(cars::rename).delete(cars::delete))
        .route("/api/cars/{id}/open", post(cars::open))
        .route("/api/people", get(people::list))
        .route(
            "/api/people/{id}",
            patch(people::update).delete(people::delete),
        )
        .route("/api/people/{id}/reset", post(people::reset))
        .route("/api/links", get(people::links).post(people::invite))
        .route("/api/links/{id}", delete(people::withdraw))
        .fallback(gateway)
        .method_not_allowed_fallback(method_not_allowed)
        .layer(DefaultBodyLimit::max(JSON_LIMIT))
        .layer(from_fn_with_state(server.clone(), check_site))
        .layer(from_fn(security::check_origin))
        .layer(CompressionLayer::new().compress_when(compress_when()))
        .layer(from_fn(security::set_headers))
        .with_state(server)
}

async fn healthz(State(server): State<Shared>) -> ApiResult<Json<Value>> {
    server
        .db
        .call(|conn| Ok(conn.query_row("SELECT 1", [], |_| Ok(()))?))
        .await?;
    Ok(Json(json!({ "ok": true })))
}

/// On top of `security::check_origin`: the site has to be the configured one, and what
/// the browser itself says about the origin of a write has to agree.
async fn check_site(State(server): State<Shared>, req: Request, next: Next) -> ApiResult<Response> {
    if foreign(&server, req.method(), req.headers()) {
        return Err(ApiError::new(
            StatusCode::FORBIDDEN,
            "this request does not come from this site (check E46_URL)",
        ));
    }
    Ok(next.run(req).await)
}

fn foreign(server: &Server, method: &Method, headers: &HeaderMap) -> bool {
    if matches!(*method, Method::GET | Method::HEAD | Method::OPTIONS) {
        return false;
    }
    let from_elsewhere = headers
        .get("sec-fetch-site")
        .is_some_and(|site| site != "same-origin" && site != "none");
    let origin = headers.get(header::ORIGIN);
    from_elsewhere
        || (server.settings.url.as_ref())
            .zip(origin)
            .is_some_and(|(url, origin)| !security::same_origin(origin, url))
}

fn page(headers: &HeaderMap) -> ApiResult<Response> {
    assets::file("enter.html", headers)
}

async fn login_page(
    State(server): State<Shared>,
    user: Result<User, ApiError>,
    headers: HeaderMap,
) -> ApiResult<Response> {
    if user.is_ok() {
        Ok(Redirect::to("/").into_response())
    } else if server.setup_code().is_some() && !has_users_now(&server).await? {
        Ok(Redirect::to("/setup").into_response())
    } else {
        page(&headers)
    }
}

/// The command line can add the first account while the server runs.
async fn has_users_now(server: &Shared) -> ApiResult<bool> {
    let any = server.db.call(|conn| Ok(store::has_users(conn)?)).await?;
    if any {
        server.setup_done();
    }
    Ok(any)
}

async fn setup_page(State(server): State<Shared>, headers: HeaderMap) -> ApiResult<Response> {
    if has_users_now(&server).await? {
        Ok(Redirect::to("/login").into_response())
    } else {
        page(&headers)
    }
}

async fn link_page(headers: HeaderMap) -> ApiResult<Response> {
    page(&headers)
}

/// Everything that belongs to a car, and the page itself.
async fn gateway(State(server): State<Shared>, req: Request) -> ApiResult<Response> {
    let (mut parts, body) = req.into_parts();
    let path = parts.uri.path().to_owned();
    let reading = matches!(parts.method, Method::GET | Method::HEAD);
    let file = path.trim_start_matches('/');
    if reading && (PUBLIC_FILES.contains(&file) || file.starts_with("fonts/")) {
        return assets::file(file, &parts.headers);
    }

    let user = match User::from_request_parts(&mut parts, &server).await {
        Err(err)
            if err.status == StatusCode::UNAUTHORIZED
                && wants_page(&parts.method, &parts.headers) =>
        {
            return Ok(Redirect::to("/login").into_response());
        }
        user => user?,
    };
    if let Some(car) = parts.headers.get(CAR_HEADER)
        && car.as_bytes() != user.car.id.as_bytes()
    {
        return Err(ApiError::new(
            StatusCode::CONFLICT,
            "another car was opened in this browser, reload the page",
        ));
    }
    if reading && matches!(file, "" | "index.html") {
        return index(&user);
    }

    let account = server.garages.account(&user.id);
    let car = server.garages.open(&user.id, &user.car.id).await?;
    let import = path == "/api/import";
    let upload = parts.method == Method::POST && UPLOADS.contains(&path.as_str());
    let export = reading && path == "/api/export";
    let place = if upload {
        account.uploads.clone().acquire_owned().await?
    } else if export {
        account.exports.clone().try_acquire_owned().map_err(|_| {
            ApiError::new(
                StatusCode::TOO_MANY_REQUESTS,
                "two backups are being downloaded already, wait for them",
            )
        })?
    } else {
        account.requests.clone().acquire_owned().await?
    };

    let mut body = body;
    if !reading && parts.method != Method::DELETE {
        let declared = parts
            .headers
            .get(header::CONTENT_LENGTH)
            .and_then(|length| length.to_str().ok()?.parse::<u64>().ok());
        // A backup replaces what is there, so it may be as large as the whole quota.
        // What is left for it in the end is checked while it is unpacked.
        if !import {
            let size = if upload {
                0
            } else {
                declared.unwrap_or(JSON_LIMIT as u64)
            };
            server.garages.check_quota(&user.id, size).await?;
        }
        if upload {
            let limit = server.settings.quota + FORM_OVERHEAD;
            if declared.is_some_and(|length| length > limit) {
                return Err(cars::full(server.settings.quota));
            }
            body = limited(body, limit);
        }
    }

    let request = Request::from_parts(parts, body);
    let id = user.car.id;
    // On its own, because the work on files goes on when the client hangs up, and its
    // place must stay taken until then.
    let mut response = tokio::spawn(async move {
        let response = car.oneshot(request).await.into_response();
        if upload || !reading && !response.status().is_success() {
            account.changed();
        }
        if !reading && path == "/api/model" && response.status().is_success() {
            server.garages.close(&id);
        }
        if !export {
            return response;
        }
        // The file of a backup stays on disk until it has been sent.
        response.map(|body| {
            Body::from_stream(body.into_data_stream().inspect(move |_| {
                let _held = &place;
            }))
        })
    })
    .await?;

    // Revalidated every time, but no cache in between may keep it for others.
    let headers = response.headers_mut();
    if headers
        .get(header::CACHE_CONTROL)
        .is_some_and(|v| v == "no-cache")
    {
        headers.insert(
            header::CACHE_CONTROL,
            HeaderValue::from_static("private, no-cache"),
        );
    }
    Ok(response)
}

fn limited(body: Body, mut left: u64) -> Body {
    Body::from_stream(body.into_data_stream().map(move |chunk| {
        let chunk = chunk?;
        left = left
            .checked_sub(chunk.len() as u64)
            .ok_or_else(|| axum::Error::new("larger than the storage of the account"))?;
        Ok::<_, axum::Error>(chunk)
    }))
}

/// Tells the page that there are accounts, and which car it shows.
fn index(user: &User) -> ApiResult<Response> {
    let page = assets::builtin("index.html").context("no index.html")?;
    let page = std::str::from_utf8(&page)?.replacen(
        "<html ",
        &format!("<html data-accounts=\"1\" data-car=\"{}\" ", user.car.id),
        1,
    );
    let headers = [
        (header::CONTENT_TYPE, "text/html; charset=utf-8"),
        (header::CACHE_CONTROL, "no-store"),
    ];
    Ok((headers, page).into_response())
}
