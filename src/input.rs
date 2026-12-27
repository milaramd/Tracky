//! Request parsing and field validation shared by all resources.

use axum::{
    extract::{FromRequest, FromRequestParts, Request, rejection::JsonRejection},
    http::request::Parts,
};
use chrono::{Datelike, NaiveDate};
use serde::{Deserialize, Deserializer, Serialize, de::DeserializeOwned};
use serde_json::{Map, Value};

use crate::error::{ApiError, ApiResult};

pub const MAX_ID: i64 = 1 << 53;
pub const MAX_KM: i64 = 5_000_000;
pub const MAX_CENTS: i64 = 1_000_000_000;

pub type Object = Map<String, Value>;

/// A JSON object body.
pub struct Body(pub Object);

impl<S: Send + Sync> FromRequest<S> for Body {
    type Rejection = ApiError;

    async fn from_request(req: Request, state: &S) -> Result<Self, ApiError> {
        axum::Json::<Object>::from_request(req, state)
            .await
            .map(|json| Self(json.0))
            .map_err(|err| match err {
                JsonRejection::JsonDataError(_) => ApiError::bad_request("expected a JSON object"),
                err => ApiError::new(err.status(), err.body_text()),
            })
    }
}

/// `axum::extract::Path` with JSON errors.
pub struct Path<T>(pub T);

impl<T: DeserializeOwned + Send, S: Send + Sync> FromRequestParts<S> for Path<T> {
    type Rejection = ApiError;

    async fn from_request_parts(parts: &mut Parts, state: &S) -> Result<Self, ApiError> {
        axum::extract::Path::from_request_parts(parts, state)
            .await
            .map(|path| Self(path.0))
            .map_err(|err| ApiError::new(err.status(), err.body_text()))
    }
}

/// `axum::extract::Query` with JSON errors.
pub struct Query<T>(pub T);

impl<T: DeserializeOwned, S: Send + Sync> FromRequestParts<S> for Query<T> {
    type Rejection = ApiError;

    async fn from_request_parts(parts: &mut Parts, state: &S) -> Result<Self, ApiError> {
        axum::extract::Query::from_request_parts(parts, state)
            .await
            .map(|query| Self(query.0))
            .map_err(|err| ApiError::new(err.status(), err.body_text()))
    }
}

/// Trims and checks a value. Errors are messages for the user.
pub trait Validate {
    fn validate(&mut self) -> Result<(), String>;
}

/// Builds a validated `T`. `null` means "use the default", like a missing key.
pub fn parse<T: DeserializeOwned + Validate>(mut fields: Object) -> ApiResult<T> {
    fields.retain(|_, value| !value.is_null());
    let mut value: T = serde_json::from_value(Value::Object(fields))
        .map_err(|err| ApiError::bad_request(err.to_string()))?;
    value.validate().map_err(ApiError::bad_request)?;
    Ok(value)
}

/// Applies a partial update to `current`; `null` resets a field, unknown keys are ignored.
pub fn merge<T>(current: &T, patch: Object) -> ApiResult<T>
where
    T: Serialize + DeserializeOwned + Validate,
{
    let mut fields: Object = serde_json::from_value(serde_json::to_value(current)?)?;
    for (key, value) in patch {
        if let Some(field) = fields.get_mut(&key) {
            *field = value;
        }
    }
    parse(fields)
}

pub fn text(field: &str, value: &mut String, max: usize) -> Result<(), String> {
    let trimmed = value.trim();
    if trimmed.chars().count() > max {
        return Err(format!("{field} is longer than {max} characters"));
    }
    if trimmed
        .chars()
        .any(|c| c.is_control() && !matches!(c, '\n' | '\r' | '\t'))
    {
        return Err(format!("{field} contains control characters"));
    }
    if trimmed.len() != value.len() {
        *value = trimmed.to_owned();
    }
    Ok(())
}

pub fn required_text(field: &str, value: &mut String, max: usize) -> Result<(), String> {
    text(field, value, max)?;
    if value.is_empty() {
        return Err(format!("{field} must not be empty"));
    }
    Ok(())
}

/// Blank optional text becomes `None`.
pub fn optional_text(field: &str, value: &mut Option<String>, max: usize) -> Result<(), String> {
    if let Some(inner) = value {
        text(field, inner, max)?;
        if inner.is_empty() {
            *value = None;
        }
    }
    Ok(())
}

pub fn optional_range(field: &str, value: Option<i64>, max: i64) -> Result<(), String> {
    match value {
        Some(value) if !(0..=max).contains(&value) => {
            Err(format!("{field} must be between 0 and {max}"))
        }
        _ => Ok(()),
    }
}

/// Links are rendered as such, so no javascript: and friends.
pub fn optional_url(field: &str, value: &mut Option<String>) -> Result<(), String> {
    optional_text(field, value, 2000)?;
    match value {
        Some(url) if !["http://", "https://"].iter().any(|s| url.starts_with(s)) => {
            Err(format!("{field} must start with http:// or https://"))
        }
        _ => Ok(()),
    }
}

pub fn date(field: &str, value: NaiveDate) -> Result<(), String> {
    if (1900..=2100).contains(&value.year()) {
        Ok(())
    } else {
        Err(format!("{field} is out of range"))
    }
}

pub fn optional_date(field: &str, value: Option<NaiveDate>) -> Result<(), String> {
    value.map_or(Ok(()), |value| date(field, value))
}

pub fn row_id(value: i64) -> Result<(), String> {
    if (1..=MAX_ID).contains(&value) {
        Ok(())
    } else {
        Err(format!("invalid id {value}"))
    }
}

/// Date inputs send an empty string when cleared.
pub fn blank_date<'de, D: Deserializer<'de>>(de: D) -> Result<Option<NaiveDate>, D::Error> {
    match Option::<String>::deserialize(de)?.as_deref().map(str::trim) {
        None | Some("") => Ok(None),
        Some(text) => text.parse().map(Some).map_err(serde::de::Error::custom),
    }
}
