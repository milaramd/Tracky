//! Live prices from the eBay Browse API, with the owner's own developer keys. Besides
//! logging in with Google the only place that talks to the outside, and only when asked
//! to. Offers are not stored.

use std::{
    sync::{Mutex, PoisonError},
    time::Duration,
};

use axum::{Json, extract::State};
use base64::prelude::{BASE64_STANDARD, Engine};
use chrono::{DateTime, TimeDelta, Utc};
use rusqlite::{Connection, OptionalExtension};
use serde::{Deserialize, Serialize, de::DeserializeOwned};
use serde_json::Value;
use ureq::{
    Agent,
    http::{Response, StatusCode, header},
    tls::{RootCerts, TlsConfig},
};

use crate::{
    app::Shared,
    config::EbayConfig,
    error::{ApiError, ApiResult},
    input::{self, Body, Object, Query},
    sheet,
};

const TIMEOUT: Duration = Duration::from_secs(10);
const MAX_RESPONSE: u64 = 4 * 1024 * 1024;
const SCOPE: &str = "https://api.ebay.com/oauth/api_scope";
const MARKETPLACE: &str = "EBAY_ES";
const FILTER: &str =
    "buyingOptions:{FIXED_PRICE},conditions:{NEW},deliveryCountry:ES,priceCurrency:EUR";
/// More than are shown: eBay returns the best matches, not the cheapest.
const SEARCH_LIMIT: &str = "50";
const MAX_OFFERS: usize = 20;
const SETTING: &str = "ebay";

pub struct Ebay {
    url: String,
    fixed_keys: Option<Keys>,
    agent: Agent,
    token: Mutex<Option<Token>>,
}

#[derive(Clone, PartialEq, Serialize, Deserialize)]
struct Keys {
    client_id: String,
    client_secret: String,
}

#[derive(Clone)]
struct Token {
    keys: Keys,
    value: String,
    valid_until: DateTime<Utc>,
}

#[derive(Debug, Serialize)]
struct Offer {
    title: String,
    price_cents: i64,
    /// `None` when eBay does not say.
    shipping_cents: Option<i64>,
    seller: Option<String>,
    url: String,
}

enum Failure {
    /// eBay does not accept the keys.
    Refused,
    Trouble(String),
}

impl From<Failure> for ApiError {
    fn from(failure: Failure) -> Self {
        Self::bad_gateway(match failure {
            Failure::Refused => "eBay refuses the keys, check them in the settings".into(),
            Failure::Trouble(message) => message,
        })
    }
}

pub fn agent() -> Agent {
    // Built-in root certificates: those of an Android system cannot be read.
    let tls = TlsConfig::builder().root_certs(RootCerts::WebPki).build();
    Agent::config_builder()
        .timeout_global(Some(TIMEOUT))
        .http_status_as_error(false)
        .max_redirects(0)
        .user_agent("e46")
        .tls_config(tls)
        .build()
        .into()
}

impl Ebay {
    pub fn new(config: EbayConfig) -> Self {
        Self {
            url: config.url,
            fixed_keys: config.keys.map(|(client_id, client_secret)| Keys {
                client_id,
                client_secret,
            }),
            agent: agent(),
            token: Mutex::new(None),
        }
    }

    fn keys(&self, conn: &Connection) -> ApiResult<Option<Keys>> {
        match &self.fixed_keys {
            Some(keys) => Ok(Some(keys.clone())),
            None => stored_keys(conn),
        }
    }

    fn request_token(&self, keys: &Keys) -> Result<Token, Failure> {
        #[derive(Deserialize)]
        struct Granted {
            access_token: String,
            expires_in: u32,
        }

        let credentials =
            BASE64_STANDARD.encode(format!("{}:{}", keys.client_id, keys.client_secret));
        let response = self
            .agent
            .post(format!("{}/identity/v1/oauth2/token", self.url))
            .header(header::AUTHORIZATION, format!("Basic {credentials}"))
            .send_form([("grant_type", "client_credentials"), ("scope", SCOPE)])
            .map_err(unreachable)?;
        if matches!(response.status().as_u16(), 400 | 401 | 403) {
            return Err(Failure::Refused);
        }
        let granted: Granted = read(response)?;
        // A little early, so that it does not expire on the way.
        let lifetime = TimeDelta::seconds(i64::from(granted.expires_in) - 120);
        let token = Token {
            keys: keys.clone(),
            value: granted.access_token,
            valid_until: Utc::now() + lifetime,
        };
        *self.token.lock().unwrap_or_else(PoisonError::into_inner) = Some(token.clone());
        Ok(token)
    }

    fn cached_token(&self, keys: &Keys) -> Option<Token> {
        let token = self.token.lock().unwrap_or_else(PoisonError::into_inner);
        token
            .clone()
            .filter(|token| token.keys == *keys && token.valid_until > Utc::now())
    }

    fn search(&self, keys: &Keys, query: &str) -> Result<Vec<Offer>, Failure> {
        let mut response = None;
        if let Some(token) = self.cached_token(keys) {
            response = Some(self.request_search(&token, query)?)
                .filter(|response| response.status() != StatusCode::UNAUTHORIZED);
        }
        let response = match response {
            Some(response) => response,
            None => self.request_search(&self.request_token(keys)?, query)?,
        };
        match response.status() {
            StatusCode::UNAUTHORIZED => Err(Failure::Refused),
            StatusCode::FORBIDDEN => Err(Failure::Trouble(
                "eBay does not let these keys search: they need access to the Browse API".into(),
            )),
            _ => Ok(offers(read(response)?)),
        }
    }

    fn request_search(&self, token: &Token, query: &str) -> Result<Response<ureq::Body>, Failure> {
        self.agent
            .get(format!("{}/buy/browse/v1/item_summary/search", self.url))
            .query("q", query)
            .query("limit", SEARCH_LIMIT)
            .query("filter", FILTER)
            .header(header::AUTHORIZATION, format!("Bearer {}", token.value))
            .header("X-EBAY-C-MARKETPLACE-ID", MARKETPLACE)
            .call()
            .map_err(unreachable)
    }
}

fn unreachable(err: ureq::Error) -> Failure {
    tracing::warn!("eBay request failed: {err}");
    Failure::Trouble(match err {
        ureq::Error::Timeout(_) => "eBay did not answer in time, try again".into(),
        _ => "eBay cannot be reached, check the internet connection".into(),
    })
}

fn read<T: DeserializeOwned>(mut response: Response<ureq::Body>) -> Result<T, Failure> {
    let status = response.status();
    if status == StatusCode::TOO_MANY_REQUESTS {
        return Err(Failure::Trouble(
            "eBay allows no more searches for now, try again later".into(),
        ));
    }
    if status != StatusCode::OK {
        tracing::warn!("eBay answered with {status}");
        return Err(Failure::Trouble(format!(
            "eBay answered with an error ({})",
            status.as_u16()
        )));
    }
    let body = response.body_mut().with_config().limit(MAX_RESPONSE);
    body.read_json().map_err(|err| match err {
        // Without the details: they can quote the response, and that may be a token.
        ureq::Error::Json(_) => {
            tracing::warn!("eBay sent something other than the expected JSON");
            Failure::Trouble("eBay sent an answer that cannot be read".into())
        }
        err => unreachable(err),
    })
}

#[derive(Deserialize)]
struct Found {
    /// Missing when nothing was found.
    #[serde(default, rename = "itemSummaries")]
    items: Vec<Value>,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Item {
    title: String,
    price: Amount,
    #[serde(default)]
    shipping_options: Vec<ShippingOption>,
    seller: Option<Seller>,
    item_web_url: String,
}

#[derive(Deserialize)]
struct Amount {
    value: String,
    currency: String,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct ShippingOption {
    shipping_cost: Option<Amount>,
}

#[derive(Deserialize)]
struct Seller {
    username: Option<String>,
}

impl Amount {
    fn cents(&self) -> Option<i64> {
        (self.currency == "EUR")
            .then(|| sheet::price(&self.value, ',').ok())
            .flatten()
    }
}

/// Cheapest first, shipping included where it is known. Items without a price in euros
/// or a safe link are left out.
fn offers(found: Found) -> Vec<Offer> {
    let mut offers: Vec<Offer> = found
        .items
        .into_iter()
        .filter_map(|item| serde_json::from_value::<Item>(item).ok())
        .filter(|item| item.item_web_url.starts_with("https://"))
        .filter_map(|item| {
            let shipping = item.shipping_options.first();
            Some(Offer {
                price_cents: item.price.cents()?,
                shipping_cents: shipping
                    .and_then(|option| option.shipping_cost.as_ref())
                    .and_then(Amount::cents),
                title: item.title,
                seller: item.seller.and_then(|seller| seller.username),
                url: item.item_web_url,
            })
        })
        .collect();
    offers.sort_by_key(|offer| offer.price_cents + offer.shipping_cents.unwrap_or(0));
    offers.truncate(MAX_OFFERS);
    offers
}

fn stored_keys(conn: &Connection) -> ApiResult<Option<Keys>> {
    let json: Option<String> = conn
        .query_row(
            "SELECT value FROM settings WHERE key = ?",
            [SETTING],
            |row| row.get(0),
        )
        .optional()?;
    Ok(json.map(|json| serde_json::from_str(&json)).transpose()?)
}

fn store_keys(conn: &Connection, keys: Option<&Keys>) -> ApiResult<()> {
    match keys {
        Some(keys) => conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
            [SETTING, &serde_json::to_string(keys)?],
        )?,
        None => conn.execute("DELETE FROM settings WHERE key = ?", [SETTING])?,
    };
    Ok(())
}

#[derive(Serialize)]
pub struct Configured {
    configured: bool,
}

pub async fn settings(State(app): State<Shared>) -> ApiResult<Json<Configured>> {
    let shared = app.clone();
    app.db
        .call(move |conn| {
            Ok(Json(Configured {
                configured: shared.ebay.keys(conn)?.is_some(),
            }))
        })
        .await
}

/// Stores the keys once eBay has accepted them; empty ones remove what is stored.
pub async fn configure(State(app): State<Shared>, Body(body): Body) -> ApiResult<Json<Configured>> {
    if app.ebay.fixed_keys.is_some() {
        return Err(ApiError::bad_request(
            "the keys are set with E46_EBAY_ID and E46_EBAY_SECRET on the server",
        ));
    }
    let keys = parse_keys(&body).map_err(ApiError::bad_request)?;
    if let Some(keys) = keys.clone() {
        let shared = app.clone();
        tokio::task::spawn_blocking(move || shared.ebay.request_token(&keys))
            .await?
            .map_err(|failure| match failure {
                Failure::Refused => {
                    ApiError::bad_request("eBay refuses these keys: use the production keyset")
                }
                failure => failure.into(),
            })?;
    }
    app.db
        .call(move |conn| {
            store_keys(conn, keys.as_ref())?;
            Ok(Json(Configured {
                configured: keys.is_some(),
            }))
        })
        .await
}

/// By hand, because the errors of `input::parse` quote what they complain about.
fn parse_keys(body: &Object) -> Result<Option<Keys>, String> {
    let field = |name: &str| match body.get(name) {
        None | Some(Value::Null) => Ok(String::new()),
        Some(Value::String(text)) => {
            let text = text.trim();
            if text.len() <= 200 && text.chars().all(|c| c.is_ascii_graphic()) {
                Ok(text.to_owned())
            } else {
                Err(format!("{name} does not look like an eBay key"))
            }
        }
        Some(_) => Err(format!("{name} must be text")),
    };
    let keys = Keys {
        client_id: field("client_id")?,
        client_secret: field("client_secret")?,
    };
    match (keys.client_id.is_empty(), keys.client_secret.is_empty()) {
        (true, true) => Ok(None),
        (false, false) => Ok(Some(keys)),
        _ => Err("eBay needs both the client id and the client secret".into()),
    }
}

#[derive(Deserialize)]
pub struct Search {
    #[serde(default)]
    q: String,
}

#[derive(Serialize)]
pub struct Prices {
    configured: bool,
    offers: Vec<Offer>,
}

pub async fn prices(
    State(app): State<Shared>,
    Query(Search { mut q }): Query<Search>,
) -> ApiResult<Json<Prices>> {
    input::required_text("q", &mut q, 100).map_err(ApiError::bad_request)?;
    let shared = app.clone();
    let keys = app.db.call(move |conn| shared.ebay.keys(conn)).await?;
    let Some(keys) = keys else {
        return Ok(Json(Prices {
            configured: false,
            offers: Vec::new(),
        }));
    };
    let shared = app.clone();
    let offers = tokio::task::spawn_blocking(move || shared.ebay.search(&keys, &q)).await??;
    Ok(Json(Prices {
        configured: true,
        offers,
    }))
}
