//! `accounts.db`: who may log in, and which car folders are theirs. What is in a car
//! never goes here, and nothing here ends up in a backup of a car.

use std::{fs, os::unix::fs::PermissionsExt, path::Path, sync::Arc, time::Duration};

use anyhow::Context;
use chrono::Utc;
use rusqlite::{Connection, OptionalExtension, TransactionBehavior, params};
use serde::Serialize;
use sha2::{Digest, Sha256};

use crate::{
    db::{Db, now, text_enum},
    error::{ApiError, ApiResult},
    input,
};

/// Each entry moves the schema one `user_version` forward. Append only.
const MIGRATIONS: &[&str] = &["
    CREATE TABLE users (
        id         TEXT PRIMARY KEY,
        name       TEXT NOT NULL,
        name_key   TEXT NOT NULL UNIQUE,
        password   TEXT,
        admin      INTEGER NOT NULL,
        disabled   INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL
    ) WITHOUT ROWID;

    CREATE TABLE cars (
        id         TEXT PRIMARY KEY,
        user_id    TEXT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
        name       TEXT NOT NULL,
        created_at TEXT NOT NULL
    );
    CREATE INDEX cars_by_user ON cars (user_id);

    CREATE TABLE sessions (
        token_hash TEXT PRIMARY KEY,
        user_id    TEXT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
        car_id     TEXT REFERENCES cars (id) ON DELETE SET NULL,
        expires_at INTEGER NOT NULL
    ) WITHOUT ROWID;
    CREATE INDEX sessions_by_user ON sessions (user_id);

    -- One-time links. Without a user it is an invitation.
    CREATE TABLE links (
        token_hash TEXT PRIMARY KEY,
        user_id    TEXT REFERENCES users (id) ON DELETE CASCADE,
        note       TEXT NOT NULL,
        expires_at INTEGER NOT NULL
    ) WITHOUT ROWID;
"];

pub const FILE: &str = "accounts.db";
pub const FIRST_CAR: &str = "BMW E46";
pub const MAX_CARS: usize = 10;
pub const SESSION_SECONDS: i64 = 90 * 24 * 60 * 60;
const INVITE_SECONDS: i64 = 7 * 24 * 60 * 60;
const RESET_SECONDS: i64 = 24 * 60 * 60;

pub fn open(data_dir: &Path) -> anyhow::Result<Db> {
    let path = data_dir.join(FILE);
    let mut conn =
        Connection::open(&path).with_context(|| format!("cannot open {}", path.display()))?;
    // Before the first write: SQLite gives the -wal and -shm files the same mode.
    fs::set_permissions(&path, fs::Permissions::from_mode(0o600))?;
    conn.busy_timeout(Duration::from_secs(5))?;
    conn.pragma_update(None, "journal_mode", "WAL")?;
    conn.pragma_update(None, "synchronous", "NORMAL")?;
    conn.pragma_update(None, "foreign_keys", true)?;
    // The command line may write at the same time: take the lock before reading.
    conn.set_transaction_behavior(TransactionBehavior::Immediate);

    let tx = conn.transaction()?;
    let version: u32 = tx.pragma_query_value(None, "user_version", |row| row.get(0))?;
    let pending = MIGRATIONS
        .get(version as usize..)
        .context("accounts.db was written by a newer version of e46")?;
    for sql in pending {
        tx.execute_batch(sql)?;
    }
    tx.pragma_update(None, "user_version", MIGRATIONS.len() as u32)?;
    tx.commit()?;
    Ok(Db(Arc::new(conn.into())))
}

/// Random, never derived from a name: ids are folder names.
pub fn new_id() -> ApiResult<String> {
    let mut id = [0; 8];
    getrandom::fill(&mut id)?;
    Ok(hex::encode(id))
}

pub fn new_token() -> ApiResult<String> {
    let mut token = [0; 32];
    getrandom::fill(&mut token)?;
    Ok(hex::encode(token))
}

/// Tokens have 256 random bits, a plain hash is enough.
pub fn token_hash(token: &str) -> String {
    hex::encode(Sha256::digest(token))
}

pub fn name_key(name: &str) -> String {
    name.trim().to_lowercase()
}

pub fn check_name(name: &str) -> ApiResult<String> {
    let name = name.trim();
    let allowed = |c: char| c.is_alphanumeric() || matches!(c, '.' | '_' | '-');
    if !(2..=32).contains(&name.chars().count()) || !name.chars().all(allowed) {
        return Err(ApiError::bad_request(
            "a name has 2 to 32 letters, digits, dots, dashes or underscores",
        ));
    }
    Ok(name.to_owned())
}

pub fn car_name(mut name: String) -> ApiResult<String> {
    input::required_text("name", &mut name, 60).map_err(ApiError::bad_request)?;
    Ok(name)
}

pub fn has_users(conn: &Connection) -> rusqlite::Result<bool> {
    conn.prepare("SELECT 1 FROM users")?.exists([])
}

/// With one empty car. Returns the id.
pub fn create_user(
    conn: &Connection,
    name: &str,
    password: Option<&str>,
    admin: bool,
) -> ApiResult<String> {
    let name = check_name(name)?;
    let taken = conn
        .prepare("SELECT 1 FROM users WHERE name_key = ?")?
        .exists([name_key(&name)])?;
    if taken {
        return Err(ApiError::new(
            axum::http::StatusCode::CONFLICT,
            "this name is taken",
        ));
    }
    let id = new_id()?;
    conn.execute(
        "INSERT INTO users (id, name, name_key, password, admin, created_at)
         VALUES (?, ?, ?, ?, ?, ?)",
        params![id, name, name_key(&name), password, admin, now()],
    )?;
    create_car(conn, &id, FIRST_CAR)?;
    Ok(id)
}

pub fn create_car(conn: &Connection, user_id: &str, name: &str) -> ApiResult<String> {
    let id = new_id()?;
    conn.execute(
        "INSERT INTO cars (id, user_id, name, created_at) VALUES (?, ?, ?, ?)",
        [&id, user_id, name, &now()],
    )?;
    Ok(id)
}

#[derive(Serialize)]
pub struct Car {
    pub id: String,
    pub name: String,
}

/// Oldest first.
pub fn cars(conn: &Connection, user_id: &str) -> rusqlite::Result<Vec<Car>> {
    conn.prepare_cached("SELECT id, name FROM cars WHERE user_id = ? ORDER BY rowid")?
        .query_map([user_id], |row| {
            Ok(Car {
                id: row.get(0)?,
                name: row.get(1)?,
            })
        })?
        .collect()
}

pub fn start_session(conn: &Connection, user_id: &str) -> ApiResult<String> {
    let now = Utc::now().timestamp();
    conn.execute("DELETE FROM sessions WHERE expires_at <= ?", [now])?;
    let token = new_token()?;
    conn.execute(
        "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
        params![token_hash(&token), user_id, now + SESSION_SECONDS],
    )?;
    Ok(token)
}

pub fn end_sessions(conn: &Connection, user_id: &str) -> rusqlite::Result<()> {
    conn.execute("DELETE FROM sessions WHERE user_id = ?", [user_id])
        .map(drop)
}

text_enum!(LinkKind {
    Invite = "invite",
    Reset = "reset",
});

pub struct Link {
    /// Whose password it sets; `None` for an invitation.
    pub user_id: Option<String>,
    pub user_name: Option<String>,
}

/// Returns the path of the page. The token sits behind the #, which browsers do not
/// send: it stays out of the logs of the proxy.
pub fn create_link(conn: &Connection, user_id: Option<&str>, note: &str) -> ApiResult<String> {
    let now = Utc::now().timestamp();
    conn.execute(
        "DELETE FROM links WHERE expires_at <= ? OR user_id = ?",
        params![now, user_id],
    )?;
    let token = new_token()?;
    let (page, seconds) = match user_id {
        Some(_) => (LinkKind::Reset, RESET_SECONDS),
        None => (LinkKind::Invite, INVITE_SECONDS),
    };
    conn.execute(
        "INSERT INTO links (token_hash, user_id, note, expires_at) VALUES (?, ?, ?, ?)",
        params![token_hash(&token), user_id, note, now + seconds],
    )?;
    Ok(format!("/{}#{token}", page.as_str()))
}

pub fn find_link(conn: &Connection, token: &str) -> ApiResult<Link> {
    conn.query_row(
        "SELECT user_id, name FROM links LEFT JOIN users ON users.id = user_id
         WHERE token_hash = ? AND expires_at > ?",
        params![token_hash(token), Utc::now().timestamp()],
        |row| {
            Ok(Link {
                user_id: row.get(0)?,
                user_name: row.get(1)?,
            })
        },
    )
    .optional()?
    .ok_or_else(|| {
        ApiError::not_found("this link is not valid: it was used, has expired or was withdrawn")
    })
}

pub fn use_link(conn: &Connection, token: &str) -> ApiResult<Link> {
    let link = find_link(conn, token)?;
    conn.execute(
        "DELETE FROM links WHERE token_hash = ?",
        [token_hash(token)],
    )?;
    Ok(link)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn names() {
        for good in ["marcel", "Núria", "a.b-c_1", " padded "] {
            assert!(check_name(good).is_ok(), "{good}");
        }
        for bad in [
            "",
            "a",
            "a b",
            "../x",
            "a/b",
            "a\0b",
            "<b>",
            &"x".repeat(33),
        ] {
            assert!(check_name(bad).is_err(), "{bad}");
        }
        assert_eq!(name_key(" Núria"), "núria");
    }

    #[test]
    fn a_link_works_once() {
        let dir = tempfile::tempdir().unwrap();
        let db = open(dir.path()).unwrap();
        let conn = db.0.lock().unwrap();
        let user = create_user(&conn, "a1", None, false).ok().unwrap();
        let first = create_link(&conn, Some(&user), "").ok().unwrap();
        let second = create_link(&conn, Some(&user), "").ok().unwrap();
        let token = |link: &str| link.split_once('#').unwrap().1.to_owned();
        assert!(use_link(&conn, &token(&first)).is_err(), "replaced");
        assert!(use_link(&conn, &token(&second)).is_ok());
        assert!(use_link(&conn, &token(&second)).is_err(), "used");
    }
}
