use axum::{Json, extract::State};
use rusqlite::Connection;
use serde_json::Value;

use crate::{
    app::Shared,
    error::{ApiError, ApiResult},
    input::{Body, MAX_KM, Object},
};

const MAX_BYTES: usize = 16 * 1024;
const MAX_KEYS: usize = 100;
const MAX_KEY_LENGTH: usize = 64;

pub fn validate(car: &Object) -> Result<(), String> {
    if car.len() > MAX_KEYS {
        return Err(format!("car has more than {MAX_KEYS} fields"));
    }
    if car
        .keys()
        .any(|key| key.is_empty() || key.len() > MAX_KEY_LENGTH)
    {
        return Err(format!("field names must have 1 to {MAX_KEY_LENGTH} bytes"));
    }
    if let Some(km) = car.get("km")
        && !km.as_i64().is_some_and(|km| (0..=MAX_KM).contains(&km))
    {
        return Err(format!("km must be a whole number between 0 and {MAX_KM}"));
    }
    if Value::from(car.clone()).to_string().len() > MAX_BYTES {
        return Err("car is too large".into());
    }
    Ok(())
}

pub fn load(conn: &Connection) -> anyhow::Result<Object> {
    let json: String = conn.query_row("SELECT data FROM car", [], |row| row.get(0))?;
    Ok(serde_json::from_str(&json)?)
}

pub fn store(conn: &Connection, car: &Object) -> anyhow::Result<()> {
    conn.execute("UPDATE car SET data = ?", [serde_json::to_string(car)?])?;
    Ok(())
}

/// The odometer only ever goes up on its own; corrections go through PATCH /api/car.
pub fn raise_km(conn: &Connection, km: i64) -> anyhow::Result<()> {
    let mut car = load(conn)?;
    if car
        .get("km")
        .and_then(Value::as_i64)
        .is_none_or(|old| km > old)
    {
        car.insert("km".into(), km.into());
        store(conn, &car)?;
    }
    Ok(())
}

/// Shallow merge; `null` removes a field.
pub async fn update(State(app): State<Shared>, Body(patch): Body) -> ApiResult<Json<Object>> {
    app.db
        .call(move |conn| {
            let tx = conn.transaction()?;
            let mut car = load(&tx)?;
            for (key, value) in patch {
                if value.is_null() {
                    car.remove(&key);
                } else {
                    car.insert(key, value);
                }
            }
            validate(&car).map_err(ApiError::bad_request)?;
            store(&tx, &car)?;
            tx.commit()?;
            Ok(Json(car))
        })
        .await
}
