//! Logging in with Google: the authorization code flow of OpenID Connect, with PKCE.

use anyhow::{Context, ensure};
use axum::{
    Json,
    extract::State,
    http::{Extensions, HeaderMap, HeaderName, StatusCode, header},
    response::{AppendHeaders, IntoResponse, Redirect, Response},
};
use base64::prelude::{BASE64_URL_SAFE_NO_PAD, Engine};
use chrono::Utc;
use rusqlite::{Connection, OptionalExtension, params};
use serde::Deserialize;
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use subtle::ConstantTimeEq;

use super::{
    Shared,
    address::throttle_key,
    login::{PER_ADDRESS, User, check_signup, signup_limit},
    store::{self, SESSION_SECONDS, token_hash},
};
use crate::{
    auth::cookie,
    ebay::agent,
    error::{ApiError, ApiResult},
    input::Query,
};

const LOGIN: &str = "https://accounts.google.com/o/oauth2/v2/auth";
const TOKEN: &str = "https://oauth2.googleapis.com/token";
const CALLBACK: &str = "/api/google/callback";
const MAX_RESPONSE: u64 = 64 * 1024;
/// For choosing an account and typing its password.
const FLOW_SECONDS: i64 = 15 * 60;

#[derive(Clone)]
pub struct Google {
    pub client_id: String,
    pub client_secret: String,
    /// Changed only by tests.
    pub token_url: String,
}

/// What the page `/google` explains to the person.
type Refusal = &'static str;

#[derive(Debug, Deserialize)]
struct Identity {
    iss: String,
    aud: String,
    exp: i64,
    /// Never changes and is never given to somebody else, unlike the address.
    sub: String,
    email: String,
    #[serde(default)]
    email_verified: bool,
}

impl Google {
    pub fn new(client_id: String, client_secret: String) -> Self {
        Self {
            client_id,
            client_secret,
            token_url: TOKEN.into(),
        }
    }

    /// Blocking.
    fn identify(&self, redirect: &str, code: &str, verifier: &str) -> anyhow::Result<Identity> {
        #[derive(Deserialize)]
        struct Answer {
            id_token: Option<String>,
            error: Option<String>,
        }

        let mut response = agent().post(&self.token_url).send_form([
            ("grant_type", "authorization_code"),
            ("code", code),
            ("code_verifier", verifier),
            ("redirect_uri", redirect),
            ("client_id", &self.client_id),
            ("client_secret", &self.client_secret),
        ])?;
        let status = response.status();
        let body = response.body_mut().with_config().limit(MAX_RESPONSE);
        // Without the details: they can quote the response, and that may be a token.
        let answer: Answer = body
            .read_json()
            .ok()
            .with_context(|| format!("unreadable answer ({status})"))?;
        let token = answer.id_token.with_context(|| {
            let error = answer.error.unwrap_or_default();
            format!("no token ({status} {error})")
        })?;
        self.read(&token)
    }

    /// The signature is not checked, which the specification allows: the token comes
    /// straight from Google over TLS, never from the browser.
    fn read(&self, token: &str) -> anyhow::Result<Identity> {
        let claims = token.split('.').nth(1).context("not a token")?;
        let claims = BASE64_URL_SAFE_NO_PAD.decode(claims).ok();
        let identity: Identity = claims
            .and_then(|claims| serde_json::from_slice(&claims).ok())
            .context("unreadable token")?;
        ensure!(
            identity.iss.trim_start_matches("https://") == "accounts.google.com",
            "the token is not from Google"
        );
        ensure!(
            identity.aud == self.client_id,
            "the token is for another app"
        );
        ensure!(
            identity.exp > Utc::now().timestamp(),
            "the token has expired"
        );
        ensure!(!identity.sub.is_empty(), "the token is for nobody");
        Ok(identity)
    }
}

fn flow_cookie(server: &Shared) -> &'static str {
    if server.settings.secure_cookie {
        "__Host-e46_google"
    } else {
        "e46_google"
    }
}

fn redirect_uri(server: &Shared) -> String {
    let url = server.settings.url.as_deref().unwrap_or_default();
    format!("{url}{CALLBACK}")
}

/// One secret in a cookie serves twice. Google gets its hash as the state, which ties
/// the answer to this browser, and as the PKCE challenge, which ties the code to it.
/// Behind it stands the account to connect, if somebody is logged in.
pub async fn start(
    State(server): State<Shared>,
    user: Result<User, ApiError>,
) -> ApiResult<Response> {
    let Some(google) = &server.settings.google else {
        return Err(ApiError::not_found("this server does not use Google"));
    };
    let secret = store::new_token()?;
    let url = format!(
        "{LOGIN}?response_type=code&scope=openid%20email&prompt=select_account\
         &client_id={}&redirect_uri={}&state={}&code_challenge={}&code_challenge_method=S256",
        google.client_id,
        redirect_uri(&server),
        token_hash(&secret),
        BASE64_URL_SAFE_NO_PAD.encode(Sha256::digest(&secret)),
    );
    let flow = match user {
        Ok(user) => format!("{secret}.{}", user.id),
        Err(_) => secret,
    };
    let cookie = server.set_cookie(flow_cookie(&server), &flow, FLOW_SECONDS);
    Ok(([(header::SET_COOKIE, cookie)], Redirect::to(&url)).into_response())
}

#[derive(Deserialize)]
pub struct Answer {
    state: Option<String>,
    /// Missing when the person said no.
    code: Option<String>,
}

pub async fn callback(
    State(server): State<Shared>,
    user: Result<User, ApiError>,
    headers: HeaderMap,
    extensions: Extensions,
    Query(answer): Query<Answer>,
) -> Response {
    let result = finish(&server, user.ok(), &headers, &extensions, answer).await;
    let mut cookies: Vec<(HeaderName, String)> = vec![(
        header::SET_COOKIE,
        server.set_cookie(flow_cookie(&server), "", 0),
    )];
    let target = match result {
        Ok(session) => {
            if let Some(token) = session {
                let cookie = server.set_cookie(server.cookie_name(), &token, SESSION_SECONDS);
                cookies.push((header::SET_COOKIE, cookie));
            }
            "/".to_owned()
        }
        Err(refusal) => format!("/google#{refusal}"),
    };
    (AppendHeaders(cookies), Redirect::to(&target)).into_response()
}

/// Returns the token of a new session, or `None` if it was about connecting Google to
/// the account that is logged in.
async fn finish(
    server: &Shared,
    user: Option<User>,
    headers: &HeaderMap,
    extensions: &Extensions,
    answer: Answer,
) -> Result<Option<String>, Refusal> {
    let google = server.settings.google.clone().ok_or("trouble")?;
    let flow = cookie(headers, flow_cookie(server)).ok_or("expired")?;
    let (secret, connecting) = match flow.split_once('.') {
        Some((secret, id)) => (secret, Some(id)),
        None => (flow, None),
    };
    let state = answer.state.unwrap_or_default();
    if !bool::from(token_hash(secret).as_bytes().ct_eq(state.as_bytes())) {
        return Err("expired");
    }
    let code = answer.code.ok_or("cancelled")?;
    // Somebody else may have logged in at this browser in the meantime.
    let user = match (connecting, user) {
        (None, _) => None,
        (Some(id), Some(user)) if user.id == id => Some(user),
        _ => return Err("expired"),
    };
    let address = server.settings.proxies.client(headers, extensions);
    let attempt = server
        .throttle
        .begin(&[(format!("address {}", throttle_key(address)), PER_ADDRESS)])
        .map_err(|_| "busy")?;

    let (redirect, verifier) = (redirect_uri(server), secret.to_owned());
    let identity =
        tokio::task::spawn_blocking(move || google.identify(&redirect, &code, &verifier))
            .await
            .map_err(|_| "trouble")?
            .map_err(|err| {
                tracing::warn!("login with Google failed: {err:#}");
                "trouble"
            })?;
    attempt.succeeded();

    let gate = server.clone();
    let previous = cookie(headers, server.cookie_name()).map(token_hash);
    server
        .db
        .call(move |conn| {
            let tx = conn.transaction()?;
            let result = enter(&gate, &tx, &identity, user, || {
                gate.throttle.begin(&[signup_limit(address)]).is_ok()
            })?;
            if let Ok(Some(_)) = result {
                tx.execute("DELETE FROM sessions WHERE token_hash = ?", [previous])?;
            }
            tx.commit()?;
            Ok(result)
        })
        .await
        .map_err(|_| "trouble")?
}

fn enter(
    server: &Shared,
    conn: &Connection,
    identity: &Identity,
    user: Option<User>,
    may_create: impl FnOnce() -> bool,
) -> ApiResult<Result<Option<String>, Refusal>> {
    let known: Option<(String, bool)> = conn
        .query_row(
            "SELECT id, disabled FROM users WHERE google = ?",
            [&identity.sub],
            |row| Ok((row.get(0)?, row.get(1)?)),
        )
        .optional()?;
    let connect = |id: &str| {
        conn.execute(
            "UPDATE users SET google = ? WHERE id = ? AND google IS NULL",
            params![identity.sub, id],
        )
    };
    let id = match (known, user) {
        (Some((id, _)), Some(user)) if id == user.id => return Ok(Ok(None)),
        (Some(_), Some(_)) => return Ok(Err("other")),
        (None, Some(user)) => {
            return Ok(match connect(&user.id)? {
                0 => Err("connected"),
                _ => Ok(None),
            });
        }
        (Some((_, true)), None) => return Ok(Err("disabled")),
        (Some((id, false)), None) => id,
        (None, None) => {
            // Never into the account that has this address: whoever created it may not
            // be its owner, and would go on having the password.
            let taken = conn
                .prepare("SELECT 1 FROM users WHERE name_key = ?")?
                .exists([store::name_key(&identity.email)])?;
            if taken {
                return Ok(Err("taken"));
            }
            if check_signup(server, conn).is_err() {
                return Ok(Err("closed"));
            }
            if !identity.email_verified {
                return Ok(Err("unverified"));
            }
            if !may_create() {
                return Ok(Err("busy"));
            }
            let id = store::create_user(conn, &identity.email, None, false)?;
            connect(&id)?;
            id
        }
    };
    Ok(Ok(Some(store::start_session(conn, &id)?)))
}

/// Ends all other sessions: some may come from that Google account.
pub async fn disconnect(State(server): State<Shared>, user: User) -> ApiResult<Json<Value>> {
    server
        .db
        .call(move |conn| {
            let tx = conn.transaction()?;
            let changed = tx.execute(
                "UPDATE users SET google = NULL WHERE id = ? AND password IS NOT NULL",
                [&user.id],
            )?;
            if changed == 0 {
                return Err(ApiError::new(
                    StatusCode::CONFLICT,
                    "without a password, Google is the only way into this account",
                ));
            }
            tx.execute(
                "DELETE FROM sessions WHERE user_id = ? AND token_hash <> ?",
                [&user.id, &user.session],
            )?;
            tx.commit()?;
            Ok(Json(json!({ "ok": true })))
        })
        .await
}
