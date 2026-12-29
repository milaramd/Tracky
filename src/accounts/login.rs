//! Passwords, sessions and one-time links.

use std::{
    collections::HashMap,
    net::IpAddr,
    sync::{Arc, Mutex, PoisonError},
    time::{Duration, Instant},
};

use anyhow::anyhow;
use argon2::{
    Argon2,
    password_hash::{PasswordHasher, PasswordVerifier, phc::PasswordHash},
};
use axum::{
    Json,
    extract::{FromRequestParts, State},
    http::{Extensions, HeaderMap, StatusCode, header, request::Parts},
    response::{IntoResponse, Response},
};
use chrono::Utc;
use rusqlite::{Connection, OptionalExtension, params};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use subtle::ConstantTimeEq;
use tokio::sync::Semaphore;

use super::{
    Shared,
    address::throttle_key,
    store::{self, Car, SESSION_SECONDS, token_hash},
};
use crate::{
    auth::cookie,
    error::{ApiError, ApiResult},
    input::{Body, Object},
};

const WINDOW: Duration = Duration::from_secs(15 * 60);
pub const PER_ADDRESS: u32 = 10;
/// Each new account may fill the disk up to the quota.
const SIGNUPS_PER_ADDRESS: u32 = 5;
/// Then only invitations work.
// shortcut: one fixed number keeps strangers from filling disk and memory. When it is
// reached by real people, close idle cars and check the free disk space instead.
const MAX_ACCOUNTS: i64 = 100;
/// Higher, because whoever knows a name can use this up to keep its owner from
/// logging in. Running sessions are not affected.
const PER_ACCOUNT: u32 = 20;
/// From here on expired entries are cleared on every attempt.
const MANY_ENTRIES: usize = 10_000;

/// Each one takes 19 MB and a core for a moment.
const HASHES_AT_ONCE: usize = 2;
const HASHES_WAITING: usize = 32;

const MIN_PASSWORD: usize = 13;
const MAX_PASSWORD: usize = 256;

pub struct Passwords {
    /// Checked for names that do not exist, so that they take as long as real ones.
    decoy: String,
    running: Arc<Semaphore>,
    waiting: Arc<Semaphore>,
}

impl Passwords {
    pub fn new() -> anyhow::Result<Self> {
        Ok(Self {
            decoy: hash(&store::new_token().map_err(|err| anyhow!(err.message))?)?,
            running: Arc::new(Semaphore::new(HASHES_AT_ONCE)),
            waiting: Arc::new(Semaphore::new(HASHES_WAITING)),
        })
    }

    async fn run<T: Send + 'static>(
        &self,
        job: impl FnOnce() -> anyhow::Result<T> + Send + 'static,
    ) -> ApiResult<T> {
        let place = self.waiting.clone().try_acquire_owned().map_err(|_| {
            ApiError::new(
                StatusCode::SERVICE_UNAVAILABLE,
                "too many logins at the moment, try again shortly",
            )
        })?;
        let permit = self.running.clone().acquire_owned().await?;
        // Hashing goes on when the client hangs up, and keeps its place.
        Ok(tokio::task::spawn_blocking(move || {
            let _held = (place, permit);
            job()
        })
        .await??)
    }

    async fn hash(&self, password: String) -> ApiResult<String> {
        self.run(move || hash(&password)).await
    }

    async fn verify(&self, password: String, stored: Option<String>) -> ApiResult<bool> {
        let known = stored.is_some();
        let stored = stored.unwrap_or_else(|| self.decoy.clone());
        let matches = self
            .run(move || {
                let stored = PasswordHash::new(&stored).map_err(|err| anyhow!("{err}"))?;
                Ok(Argon2::default()
                    .verify_password(password.as_bytes(), &stored)
                    .is_ok())
            })
            .await?;
        Ok(matches && known)
    }
}

/// Argon2id with the defaults of the crate: 19 MiB, 2 passes.
fn hash(password: &str) -> anyhow::Result<String> {
    Argon2::default()
        .hash_password(password.as_bytes())
        .map(|hash| hash.to_string())
        .map_err(|err| anyhow!("cannot hash the password: {err}"))
}

fn check_password(password: &str, name: &str) -> ApiResult<()> {
    let length = password.chars().count();
    if !(MIN_PASSWORD..=MAX_PASSWORD).contains(&length) {
        return Err(ApiError::bad_request(format!(
            "a password has {MIN_PASSWORD} to {MAX_PASSWORD} characters"
        )));
    }
    let has = |kind: fn(char) -> bool| password.chars().any(kind);
    if !(has(char::is_uppercase)
        && has(char::is_lowercase)
        && has(char::is_numeric)
        && has(|c| !c.is_alphanumeric() && !c.is_whitespace()))
    {
        return Err(ApiError::bad_request(
            "a password needs an upper and a lower case letter, a number and a symbol",
        ));
    }
    let name = store::name_key(name);
    let local = name.split('@').next().unwrap_or_default();
    if local.len() > 3 && store::name_key(password).contains(local) && length < 2 * MIN_PASSWORD {
        return Err(ApiError::bad_request(
            "the password must not contain the email address",
        ));
    }
    Ok(())
}

#[derive(Default)]
pub struct Throttle(Mutex<HashMap<String, Failures>>);

struct Failures {
    count: u32,
    last: Instant,
}

/// Counted as failed from the start, so that parallel guesses cannot slip through.
#[must_use]
pub struct Attempt<'a> {
    throttle: &'a Throttle,
    keys: Vec<String>,
}

impl Throttle {
    pub fn begin(&self, limits: &[(String, u32)]) -> ApiResult<Attempt<'_>> {
        let mut entries = self.0.lock().unwrap_or_else(PoisonError::into_inner);
        if entries.len() > MANY_ENTRIES {
            entries.retain(|_, failures| failures.last.elapsed() < WINDOW);
        }
        for (key, limit) in limits {
            if entries
                .get(key)
                .is_some_and(|f| f.last.elapsed() < WINDOW && f.count >= *limit)
            {
                return Err(ApiError::new(
                    StatusCode::TOO_MANY_REQUESTS,
                    "too many attempts, try again in 15 minutes",
                ));
            }
        }
        for (key, _) in limits {
            let entry = entries.entry(key.clone()).or_insert(Failures {
                count: 0,
                last: Instant::now(),
            });
            if entry.last.elapsed() >= WINDOW {
                entry.count = 0;
            }
            entry.count += 1;
            entry.last = Instant::now();
        }
        Ok(Attempt {
            throttle: self,
            keys: limits.iter().map(|(key, _)| key.clone()).collect(),
        })
    }
}

impl Attempt<'_> {
    /// Takes back this attempt only: logging in to an own account in between must not
    /// buy more guesses at another one.
    pub fn succeeded(self) {
        let mut entries = self
            .throttle
            .0
            .lock()
            .unwrap_or_else(PoisonError::into_inner);
        for key in &self.keys {
            if let Some(entry) = entries.get_mut(key) {
                entry.count = entry.count.saturating_sub(1);
            }
        }
    }
}

/// Whoever sent the request, and the car this session has open.
pub struct User {
    pub id: String,
    pub name: String,
    pub admin: bool,
    pub car: Car,
    pub(super) session: String,
}

impl FromRequestParts<Shared> for User {
    type Rejection = ApiError;

    async fn from_request_parts(parts: &mut Parts, server: &Shared) -> ApiResult<Self> {
        let refused = || ApiError::new(StatusCode::UNAUTHORIZED, "login required");
        let token = cookie(&parts.headers, server.cookie_name()).ok_or_else(refused)?;
        let session = token_hash(token);
        server
            .db
            .call(move |conn| {
                // Without a choice, or when the car is gone, the oldest one.
                Ok(conn
                    .prepare_cached(
                        "SELECT u.id, u.name, u.admin, c.id, c.name
                         FROM sessions s
                         JOIN users u ON u.id = s.user_id
                         JOIN cars c ON c.user_id = u.id
                         WHERE s.token_hash = ? AND s.expires_at > ? AND NOT u.disabled
                         ORDER BY c.id IS s.car_id DESC, c.rowid LIMIT 1",
                    )?
                    .query_row(params![session, Utc::now().timestamp()], |row| {
                        Ok(User {
                            id: row.get(0)?,
                            name: row.get(1)?,
                            admin: row.get(2)?,
                            car: Car {
                                id: row.get(3)?,
                                name: row.get(4)?,
                            },
                            session: session.clone(),
                        })
                    })
                    .optional()?)
            })
            .await?
            .ok_or_else(refused)
    }
}

pub struct Admin(pub User);

impl FromRequestParts<Shared> for Admin {
    type Rejection = ApiError;

    async fn from_request_parts(parts: &mut Parts, server: &Shared) -> ApiResult<Self> {
        let user = User::from_request_parts(parts, server).await?;
        if user.admin {
            Ok(Self(user))
        } else {
            Err(ApiError::new(StatusCode::FORBIDDEN, "only for the admin"))
        }
    }
}

pub fn text(body: &Object, field: &str) -> ApiResult<String> {
    body.get(field)
        .and_then(Value::as_str)
        .map(str::to_owned)
        .ok_or_else(|| ApiError::bad_request(format!("{field} is required")))
}

/// Too long to be right: not worth hashing.
fn password(body: &Object, field: &str) -> ApiResult<String> {
    let password = text(body, field)?;
    if password.chars().count() > MAX_PASSWORD {
        return Err(ApiError::bad_request(format!(
            "a password has at most {MAX_PASSWORD} characters"
        )));
    }
    Ok(password)
}

fn signed_in(server: &Shared, token: &str) -> Response {
    let cookie = server.set_cookie(server.cookie_name(), token, SESSION_SECONDS);
    ([(header::SET_COOKIE, cookie)], Json(json!({ "ok": true }))).into_response()
}

fn signed_out(server: &Shared) -> Response {
    let headers = [
        (
            header::SET_COOKIE,
            server.set_cookie(server.cookie_name(), "", 0),
        ),
        // Photos are cached for a year; the next person at this browser is not to find them.
        (
            header::HeaderName::from_static("clear-site-data"),
            "\"cache\"".to_owned(),
        ),
    ];
    (headers, Json(json!({ "ok": true }))).into_response()
}

pub async fn login(
    State(server): State<Shared>,
    headers: HeaderMap,
    extensions: Extensions,
    Body(body): Body,
) -> ApiResult<Response> {
    let name = store::name_key(&text(&body, "name")?);
    if name.len() > store::MAX_EMAIL {
        return Err(ApiError::bad_request("the email address is too long"));
    }
    let password = password(&body, "password")?;
    let address = server.settings.proxies.client(&headers, &extensions);
    let attempt = server.throttle.begin(&[
        (format!("address {}", throttle_key(address)), PER_ADDRESS),
        (format!("name {name}"), PER_ACCOUNT),
    ])?;

    let found: Option<(String, Option<String>, bool)> = server
        .db
        .call(move |conn| {
            Ok(conn
                .query_row(
                    "SELECT id, password, disabled FROM users WHERE name_key = ?",
                    [name],
                    |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)),
                )
                .optional()?)
        })
        .await?;
    let (id, stored, disabled) = match found {
        Some((id, stored, disabled)) => (Some(id), stored, disabled),
        None => (None, None, false),
    };
    let matches = server.passwords.verify(password, stored.clone()).await?;
    let (Some(id), true, false) = (id, matches, disabled) else {
        tracing::warn!("failed login from {address}");
        return Err(ApiError::new(
            StatusCode::UNAUTHORIZED,
            "wrong name or password",
        ));
    };
    attempt.succeeded();

    let previous = cookie(&headers, server.cookie_name()).map(token_hash);
    let token = server
        .db
        .call(move |conn| {
            let tx = conn.transaction()?;
            // Changed, disabled or deleted while the hash was computed.
            let unchanged = tx
                .prepare("SELECT 1 FROM users WHERE id = ? AND password IS ? AND NOT disabled")?
                .exists(params![id, stored])?;
            if !unchanged {
                return Err(ApiError::new(
                    StatusCode::UNAUTHORIZED,
                    "wrong name or password",
                ));
            }
            tx.execute("DELETE FROM sessions WHERE token_hash = ?", [previous])?;
            let token = store::start_session(&tx, &id)?;
            tx.commit()?;
            Ok(token)
        })
        .await?;
    Ok(signed_in(&server, &token))
}

/// The first account, with the code from the log.
pub async fn setup(
    State(server): State<Shared>,
    headers: HeaderMap,
    extensions: Extensions,
    Body(body): Body,
) -> ApiResult<Response> {
    let done = || ApiError::new(StatusCode::CONFLICT, "the first account exists already");
    let expected = server.setup_code().ok_or_else(done)?;
    let address = server.settings.proxies.client(&headers, &extensions);
    let attempt = server
        .throttle
        .begin(&[(format!("address {}", throttle_key(address)), PER_ADDRESS)])?;
    let digest = |code: &str| {
        let plain: String = code.chars().filter(char::is_ascii_alphanumeric).collect();
        Sha256::digest(plain.to_uppercase())
    };
    if !bool::from(digest(&text(&body, "code")?).ct_eq(&digest(&expected))) {
        return Err(ApiError::new(
            StatusCode::UNAUTHORIZED,
            "wrong code: the current one is at the end of the log of the server",
        ));
    }
    attempt.succeeded();

    let name = store::check_email(&text(&body, "name")?)?;
    let password = password(&body, "password")?;
    check_password(&password, &name)?;
    let hash = server.passwords.hash(password).await?;
    let token = server
        .db
        .call(move |conn| {
            let tx = conn.transaction()?;
            if store::has_users(&tx)? {
                return Err(done());
            }
            let id = store::create_user(&tx, &name, Some(&hash), true)?;
            let token = store::start_session(&tx, &id)?;
            tx.commit()?;
            Ok(token)
        })
        .await?;
    server.setup_done();
    Ok(signed_in(&server, &token))
}

/// What the page for logging in offers.
pub async fn options(State(server): State<Shared>) -> Json<Value> {
    Json(json!({
        "signup": server.settings.signup,
        "google": server.settings.google.is_some(),
    }))
}

pub fn signup_limit(address: IpAddr) -> (String, u32) {
    (
        format!("signup {}", throttle_key(address)),
        SIGNUPS_PER_ADDRESS,
    )
}

/// The first account belongs to whoever has the setup code.
pub fn check_signup(server: &Shared, conn: &Connection) -> ApiResult<()> {
    let accounts: i64 = conn.query_row("SELECT count(*) FROM users", [], |row| row.get(0))?;
    if server.settings.signup && (1..MAX_ACCOUNTS).contains(&accounts) {
        return Ok(());
    }
    Err(ApiError::new(
        StatusCode::FORBIDDEN,
        "new accounts are by invitation only",
    ))
}

/// Without an invitation. The email address is not verified.
pub async fn register(
    State(server): State<Shared>,
    headers: HeaderMap,
    extensions: Extensions,
    Body(body): Body,
) -> ApiResult<Response> {
    let name = store::check_email(&text(&body, "name")?)?;
    let password = password(&body, "password")?;
    check_password(&password, &name)?;
    let gate = server.clone();
    // Before the expensive part, and again when it is done.
    let early = server.clone();
    server
        .db
        .call(move |conn| check_signup(&early, conn))
        .await?;
    let address = server.settings.proxies.client(&headers, &extensions);
    // Never taken back: the limit is on accounts, not on failures.
    let _ = server.throttle.begin(&[signup_limit(address)])?;
    let hash = server.passwords.hash(password).await?;
    let token = server
        .db
        .call(move |conn| {
            let tx = conn.transaction()?;
            check_signup(&gate, &tx)?;
            let id = store::create_user(&tx, &name, Some(&hash), false)?;
            let token = store::start_session(&tx, &id)?;
            tx.commit()?;
            Ok(token)
        })
        .await?;
    Ok(signed_in(&server, &token))
}

/// What a link is for, so that the page can say so.
pub async fn open_link(State(server): State<Shared>, Body(body): Body) -> ApiResult<Json<Value>> {
    let token = text(&body, "token")?;
    let link = server
        .db
        .call(move |conn| store::find_link(conn, &token))
        .await?;
    Ok(Json(json!({ "name": link.user_name })))
}

/// Creates the invited account, or sets the password of an existing one.
pub async fn use_link(State(server): State<Shared>, Body(body): Body) -> ApiResult<Response> {
    let token = text(&body, "token")?;
    let password = password(&body, "password")?;
    let given = token.clone();
    // Before the expensive part: strangers without a link get no further.
    let link = server
        .db
        .call(move |conn| store::find_link(conn, &given))
        .await?;
    let name = match link.user_name {
        Some(name) => name,
        None => store::check_email(&text(&body, "name")?)?,
    };
    check_password(&password, &name)?;
    let hash = server.passwords.hash(password).await?;

    let session = server
        .db
        .call(move |conn| {
            let tx = conn.transaction()?;
            let id = match store::use_link(&tx, &token)?.user_id {
                Some(id) => {
                    // Google too: whoever had the account before may have connected theirs.
                    tx.execute(
                        "UPDATE users SET password = ?, google = NULL WHERE id = ?",
                        [&hash, &id],
                    )?;
                    store::end_sessions(&tx, &id)?;
                    id
                }
                None => store::create_user(&tx, &name, Some(&hash), false)?,
            };
            // Of no use while the account is disabled.
            let session = store::start_session(&tx, &id)?;
            tx.commit()?;
            Ok(session)
        })
        .await?;
    Ok(signed_in(&server, &session))
}

pub async fn logout(State(server): State<Shared>, user: User) -> ApiResult<Response> {
    server
        .db
        .call(move |conn| {
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", [user.session])?;
            Ok(())
        })
        .await?;
    Ok(signed_out(&server))
}

pub async fn logout_everywhere(State(server): State<Shared>, user: User) -> ApiResult<Response> {
    server
        .db
        .call(move |conn| Ok(store::end_sessions(conn, &user.id)?))
        .await?;
    Ok(signed_out(&server))
}

/// Ends all other sessions and disconnects Google. This session goes on under a new token.
pub async fn change_password(
    State(server): State<Shared>,
    user: User,
    Body(body): Body,
) -> ApiResult<Response> {
    let current = password(&body, "current")?;
    let new = password(&body, "new")?;
    let attempt = server
        .throttle
        .begin(&[(format!("password of {}", user.id), PER_ADDRESS)])?;
    let id = user.id.clone();
    let stored: Option<String> = server
        .db
        .call(move |conn| {
            Ok(
                conn.query_row("SELECT password FROM users WHERE id = ?", [id], |row| {
                    row.get(0)
                })?,
            )
        })
        .await?;
    if !server.passwords.verify(current, stored).await? {
        return Err(ApiError::bad_request("the current password is wrong"));
    }
    attempt.succeeded();
    check_password(&new, &user.name)?;
    let hash = server.passwords.hash(new).await?;
    let token = server
        .db
        .call(move |conn| {
            let tx = conn.transaction()?;
            tx.execute(
                "UPDATE users SET password = ?, google = NULL WHERE id = ?",
                [&hash, &user.id],
            )?;
            store::end_sessions(&tx, &user.id)?;
            let token = store::start_session(&tx, &user.id)?;
            tx.execute(
                "UPDATE sessions SET car_id = ? WHERE token_hash = ?",
                [user.car.id, token_hash(&token)],
            )?;
            tx.commit()?;
            Ok(token)
        })
        .await?;
    Ok(signed_in(&server, &token))
}

impl User {
    pub async fn open_car(&self, server: &Shared, car: String) -> ApiResult<()> {
        let session = self.session.clone();
        server
            .db
            .call(move |conn| {
                conn.execute(
                    "UPDATE sessions SET car_id = ? WHERE token_hash = ?",
                    [car, session],
                )?;
                Ok(())
            })
            .await
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn attempts_count_until_they_succeed() {
        let throttle = Throttle::default();
        let limit = |name: &str| [("address".to_owned(), 3), (name.to_owned(), 5)];
        for _ in 0..10 {
            throttle.begin(&limit("own")).ok().unwrap().succeeded();
        }
        for _ in 0..3 {
            let _ = throttle.begin(&limit("other")).ok().unwrap();
        }
        assert!(throttle.begin(&limit("own")).is_err(), "address used up");
        assert!(throttle.begin(&[("other".to_owned(), 5)]).is_ok());
        assert!(throttle.begin(&[("other".to_owned(), 4)]).is_err());
    }

    #[test]
    fn weak_passwords() {
        let check = |password: &str| check_password(password, "marcel@b.es");
        assert!(check("Correct horse 1!").is_ok());
        assert!(check("Exactly-13-ch").is_ok());
        for bad in [
            "Only-12-char",
            "correct horse 1!",
            "CORRECT HORSE 1!",
            "Correct horse!!",
            "Correct horse 11",
            "Marcel-1234567",
            &"Aa1!".repeat(65),
        ] {
            assert!(check(bad).is_err(), "{bad}");
        }
        assert!(check_password("Correct horse 1!", "or@b.es").is_ok());
    }
}
