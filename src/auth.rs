use std::{
    collections::HashMap,
    net::{IpAddr, Ipv4Addr, SocketAddr},
    sync::{Mutex, PoisonError},
    time::{Duration, Instant},
};

use axum::{
    Json,
    extract::{ConnectInfo, Request, State},
    http::{Extensions, HeaderMap, Method, StatusCode, header},
    middleware::Next,
    response::{IntoResponse, Redirect, Response},
};
use chrono::Utc;
use rusqlite::params;
use serde_json::json;
use sha2::{Digest, Sha256};
use subtle::ConstantTimeEq;

use crate::{
    app::Shared,
    assets,
    error::{ApiError, ApiResult},
    input::Body,
};

const COOKIE: &str = "e46_session";
const SESSION_SECONDS: i64 = 90 * 24 * 60 * 60;
const PUBLIC_PATHS: [&str; 5] = [
    "/healthz",
    "/login",
    "/login.html",
    "/login.js",
    "/api/login",
];

const WINDOW: Duration = Duration::from_secs(15 * 60);
const MAX_FAILURES_PER_CLIENT: u32 = 5;
/// Backstop for guesses spread over many addresses.
const MAX_FAILURES_TOTAL: u32 = 100;

pub struct Auth {
    password_hash: [u8; 32],
    secure_cookie: bool,
    throttle: Mutex<Throttle>,
}

impl Auth {
    pub fn new(password: &str, secure_cookie: bool) -> Self {
        Self {
            password_hash: Sha256::digest(password).into(),
            secure_cookie,
            throttle: Mutex::default(),
        }
    }

    fn check(&self, password: &str, client: IpAddr) -> ApiResult<()> {
        let mut throttle = self.throttle.lock().unwrap_or_else(PoisonError::into_inner);
        if throttle.blocked(client) {
            return Err(ApiError::new(
                StatusCode::TOO_MANY_REQUESTS,
                "too many failed attempts, try again in 15 minutes",
            ));
        }
        // Comparing digests keeps the timing independent of the length too.
        let given: [u8; 32] = Sha256::digest(password).into();
        if bool::from(given.ct_eq(&self.password_hash)) {
            throttle.clients.remove(&client);
            Ok(())
        } else {
            throttle.record_failure(client);
            Err(ApiError::new(StatusCode::UNAUTHORIZED, "wrong password"))
        }
    }

    /// Mixing in the password ends all sessions when it changes, and the database
    /// never holds a usable token.
    fn token_hash(&self, token: &str) -> String {
        let hash = Sha256::new()
            .chain_update(self.password_hash)
            .chain_update(token)
            .finalize();
        hex::encode(hash)
    }

    fn cookie(&self, token: &str) -> String {
        let secure = if self.secure_cookie { "; Secure" } else { "" };
        format!(
            "{COOKIE}={token}; Path=/; Max-Age={SESSION_SECONDS}; HttpOnly; SameSite=Lax{secure}"
        )
    }
}

#[derive(Default)]
struct Throttle {
    clients: HashMap<IpAddr, Failures>,
}

struct Failures {
    count: u32,
    last: Instant,
}

impl Throttle {
    fn blocked(&mut self, client: IpAddr) -> bool {
        self.clients
            .retain(|_, failures| failures.last.elapsed() < WINDOW);
        let total: u32 = self.clients.values().map(|failures| failures.count).sum();
        total >= MAX_FAILURES_TOTAL
            || self
                .clients
                .get(&client)
                .is_some_and(|failures| failures.count >= MAX_FAILURES_PER_CLIENT)
    }

    fn record_failure(&mut self, client: IpAddr) {
        let failures = self.clients.entry(client).or_insert(Failures {
            count: 0,
            last: Instant::now(),
        });
        failures.count += 1;
        failures.last = Instant::now();
    }
}

/// The peer address, or the one reported by a reverse proxy on a private address.
fn client_ip(headers: &HeaderMap, extensions: &Extensions) -> IpAddr {
    let peer = extensions
        .get::<ConnectInfo<SocketAddr>>()
        .map_or(Ipv4Addr::LOCALHOST.into(), |info| {
            info.0.ip().to_canonical()
        });
    let behind_proxy = match peer {
        IpAddr::V4(ip) => ip.is_loopback() || ip.is_private(),
        IpAddr::V6(ip) => ip.is_loopback() || ip.is_unique_local(),
    };
    // Only the last entry was written by the proxy, the client controls the others.
    let forwarded = headers
        .get_all("x-forwarded-for")
        .iter()
        .next_back()
        .and_then(|value| value.to_str().ok()?.rsplit(',').next()?.trim().parse().ok());
    match forwarded {
        Some(client) if behind_proxy => client,
        _ => peer,
    }
}

pub fn cookie<'a>(headers: &'a HeaderMap, wanted: &str) -> Option<&'a str> {
    headers
        .get_all(header::COOKIE)
        .iter()
        .filter_map(|value| value.to_str().ok())
        .flat_map(|value| value.split(';'))
        .filter_map(|pair| pair.trim().split_once('='))
        .find_map(|(name, value)| (name == wanted).then_some(value))
}

async fn has_session(app: &Shared, auth: &Auth, headers: &HeaderMap) -> ApiResult<bool> {
    let Some(token) = cookie(headers, COOKIE) else {
        return Ok(false);
    };
    let hash = auth.token_hash(token);
    app.db
        .call(move |conn| {
            Ok(conn
                .prepare_cached("SELECT 1 FROM sessions WHERE token_hash = ? AND expires_at > ?")?
                .exists(params![hash, Utc::now().timestamp()])?)
        })
        .await
}

/// A person opening an address, rather than a script calling the API.
pub fn wants_page(method: &Method, headers: &HeaderMap) -> bool {
    method == Method::GET
        && headers
            .get(header::ACCEPT)
            .and_then(|accept| accept.to_str().ok())
            .is_some_and(|accept| accept.contains("text/html"))
}

pub async fn require_session(
    State(app): State<Shared>,
    req: Request,
    next: Next,
) -> ApiResult<Response> {
    let path = req.uri().path();
    if let Some(auth) = &app.auth
        && !PUBLIC_PATHS.contains(&path)
        && !has_session(&app, auth, req.headers()).await?
    {
        return if wants_page(req.method(), req.headers()) {
            Ok(Redirect::to("/login").into_response())
        } else {
            Err(ApiError::new(StatusCode::UNAUTHORIZED, "login required"))
        };
    }
    Ok(next.run(req).await)
}

pub async fn login_page(State(app): State<Shared>, headers: HeaderMap) -> ApiResult<Response> {
    let logged_in = match &app.auth {
        Some(auth) => has_session(&app, auth, &headers).await?,
        None => true,
    };
    if logged_in {
        Ok(Redirect::to("/").into_response())
    } else {
        assets::file("login.html", &headers)
    }
}

pub async fn login(
    State(app): State<Shared>,
    headers: HeaderMap,
    extensions: Extensions,
    Body(body): Body,
) -> ApiResult<Response> {
    let ok = Json(json!({ "ok": true }));
    let Some(auth) = &app.auth else {
        return Ok(ok.into_response());
    };
    let password = body
        .get("password")
        .and_then(|value| value.as_str())
        .ok_or_else(|| ApiError::bad_request("password is required"))?;
    auth.check(password, client_ip(&headers, &extensions))?;

    let mut token = [0; 32];
    getrandom::fill(&mut token)?;
    let token = hex::encode(token);
    let hash = auth.token_hash(&token);
    app.db
        .call(move |conn| {
            let now = Utc::now().timestamp();
            conn.execute("DELETE FROM sessions WHERE expires_at <= ?", [now])?;
            conn.execute(
                "INSERT INTO sessions (token_hash, expires_at) VALUES (?, ?)",
                params![hash, now + SESSION_SECONDS],
            )?;
            Ok(())
        })
        .await?;
    Ok(([(header::SET_COOKIE, auth.cookie(&token))], ok).into_response())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn forwarded_address_only_counts_behind_a_proxy() {
        let mut headers = HeaderMap::new();
        headers.insert("x-forwarded-for", "6.6.6.6, 9.9.9.9".parse().unwrap());
        let ip = |peer: &str| {
            let mut extensions = Extensions::new();
            extensions.insert(ConnectInfo(peer.parse::<SocketAddr>().unwrap()));
            client_ip(&headers, &extensions).to_string()
        };
        assert_eq!(ip("127.0.0.1:1"), "9.9.9.9");
        assert_eq!(ip("172.17.0.1:1"), "9.9.9.9");
        assert_eq!(ip("8.8.8.8:1"), "8.8.8.8");
    }
}
