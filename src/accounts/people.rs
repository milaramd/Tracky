//! What only the admin may do. None of it gives access to somebody else's car.

use axum::{Json, extract::State, http::StatusCode};
use chrono::{DateTime, SecondsFormat};
use rusqlite::{OptionalExtension, params};
use serde::Deserialize;
use serde_json::{Value, json};

use super::{Shared, login::Admin, store};
use crate::{
    error::{ApiError, ApiResult},
    input::{self, Body, Path, Query},
};

pub async fn list(State(server): State<Shared>, _: Admin) -> ApiResult<Json<Value>> {
    let people: Vec<(String, Value)> = server
        .db
        .call(|conn| {
            Ok(conn
                .prepare(
                    "SELECT id, name, admin, disabled, created_at, password IS NOT NULL, google IS NOT NULL,
                            (SELECT count(*) FROM cars WHERE user_id = users.id)
                     FROM users ORDER BY created_at, name",
                )?
                .query_map([], |row| {
                    let id: String = row.get(0)?;
                    let value = json!({
                        "id": id,
                        "name": row.get::<_, String>(1)?,
                        "admin": row.get::<_, bool>(2)?,
                        "disabled": row.get::<_, bool>(3)?,
                        "created_at": row.get::<_, String>(4)?,
                        "has_password": row.get::<_, bool>(5)?,
                        "google": row.get::<_, bool>(6)?,
                        "cars": row.get::<_, i64>(7)?,
                    });
                    Ok((id, value))
                })?
                .collect::<Result<_, _>>()?)
        })
        .await?;
    let mut list = Vec::with_capacity(people.len());
    for (id, mut value) in people {
        value["used"] = server.garages.used(&id).await?.into();
        list.push(value);
    }
    Ok(Json(
        json!({ "people": list, "quota": server.settings.quota }),
    ))
}

/// The admin's own account is out of reach here: there is always one left.
fn not_oneself(admin: &Admin, id: &str) -> ApiResult<()> {
    if admin.0.id == id {
        return Err(ApiError::bad_request(
            "this is your own account; use the command line on the server for that",
        ));
    }
    Ok(())
}

fn missing() -> ApiError {
    ApiError::not_found("no such account")
}

pub async fn update(
    State(server): State<Shared>,
    admin: Admin,
    Path(id): Path<String>,
    Body(body): Body,
) -> ApiResult<Json<Value>> {
    not_oneself(&admin, &id)?;
    let disabled = body
        .get("disabled")
        .and_then(Value::as_bool)
        .ok_or_else(|| ApiError::bad_request("disabled must be true or false"))?;
    server
        .db
        .call(move |conn| {
            let tx = conn.transaction()?;
            let changed = tx.execute(
                "UPDATE users SET disabled = ? WHERE id = ?",
                params![disabled, id],
            )?;
            if changed == 0 {
                return Err(missing());
            }
            if disabled {
                store::end_sessions(&tx, &id)?;
            }
            tx.commit()?;
            Ok(Json(json!({ "disabled": disabled })))
        })
        .await
}

#[derive(Deserialize)]
pub struct Confirmation {
    pub confirm: Option<String>,
}

/// With all cars and photos. `confirm` is the name of the account.
pub async fn delete(
    State(server): State<Shared>,
    admin: Admin,
    Path(id): Path<String>,
    Query(query): Query<Confirmation>,
) -> ApiResult<StatusCode> {
    not_oneself(&admin, &id)?;
    let user = id.clone();
    let cars = server
        .db
        .call(move |conn| {
            let tx = conn.transaction()?;
            let name: String = tx
                .query_row("SELECT name FROM users WHERE id = ?", [&user], |row| {
                    row.get(0)
                })
                .optional()?
                .ok_or_else(missing)?;
            if query.confirm.as_deref() != Some(&name) {
                return Err(ApiError::bad_request(
                    "deleting removes all cars and photos, add ?confirm=<name of the account>",
                ));
            }
            let cars = store::cars(&tx, &user)?;
            tx.execute("DELETE FROM users WHERE id = ?", [&user])?;
            tx.commit()?;
            Ok(cars)
        })
        .await?;
    server.garages.remove_user(&id, &cars).await?;
    Ok(StatusCode::NO_CONTENT)
}

pub async fn reset(
    State(server): State<Shared>,
    _: Admin,
    Path(id): Path<String>,
) -> ApiResult<(StatusCode, Json<Value>)> {
    let path = server
        .db
        .call(move |conn| {
            let tx = conn.transaction()?;
            if !tx
                .prepare("SELECT 1 FROM users WHERE id = ?")?
                .exists([&id])?
            {
                return Err(missing());
            }
            let path = store::create_link(&tx, Some(&id), "")?;
            tx.commit()?;
            Ok(path)
        })
        .await?;
    Ok((StatusCode::CREATED, Json(server.link(&path))))
}

pub async fn links(State(server): State<Shared>, _: Admin) -> ApiResult<Json<Value>> {
    server
        .db
        .call(|conn| {
            let now = chrono::Utc::now().timestamp();
            let links = conn
                .prepare(
                    "SELECT token_hash, note, expires_at, users.name
                     FROM links LEFT JOIN users ON users.id = user_id
                     WHERE expires_at > ? ORDER BY expires_at",
                )?
                .query_map([now], |row| {
                    let expires = DateTime::from_timestamp(row.get(2)?, 0).unwrap_or_default();
                    Ok(json!({
                        // Not the token: this one opens nothing.
                        "id": row.get::<_, String>(0)?,
                        "note": row.get::<_, String>(1)?,
                        "expires_at": expires.to_rfc3339_opts(SecondsFormat::Secs, true),
                        "reset_for": row.get::<_, Option<String>>(3)?,
                    }))
                })?
                .collect::<Result<Vec<_>, _>>()?;
            Ok(Json(links.into()))
        })
        .await
}

pub async fn invite(
    State(server): State<Shared>,
    _: Admin,
    Body(body): Body,
) -> ApiResult<(StatusCode, Json<Value>)> {
    let mut note = body
        .get("note")
        .and_then(Value::as_str)
        .unwrap_or_default()
        .to_owned();
    input::text("note", &mut note, 60).map_err(ApiError::bad_request)?;
    let path = server
        .db
        .call(move |conn| store::create_link(conn, None, &note))
        .await?;
    Ok((StatusCode::CREATED, Json(server.link(&path))))
}

pub async fn withdraw(
    State(server): State<Shared>,
    _: Admin,
    Path(id): Path<String>,
) -> ApiResult<StatusCode> {
    server
        .db
        .call(
            move |conn| match conn.execute("DELETE FROM links WHERE token_hash = ?", [id])? {
                0 => Err(ApiError::not_found("no such link")),
                _ => Ok(StatusCode::NO_CONTENT),
            },
        )
        .await
}
