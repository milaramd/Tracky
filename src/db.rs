use std::{
    path::Path,
    sync::{Arc, Mutex, PoisonError},
    time::Duration,
};

use anyhow::Context;
use chrono::{SecondsFormat, Utc};
use rusqlite::Connection;

use crate::{
    error::ApiResult,
    seed::{self, Seed},
};

/// Each entry moves the schema one `user_version` forward. Append only.
const MIGRATIONS: &[&str] = &[
    "
    CREATE TABLE car (
        id   INTEGER PRIMARY KEY CHECK (id = 1),
        data TEXT NOT NULL
    );
    INSERT INTO car (id, data) VALUES (1, '{}');

    CREATE TABLE part_states (
        part_id      TEXT PRIMARY KEY,
        status       TEXT NOT NULL,
        priority     INTEGER NOT NULL,
        note         TEXT NOT NULL,
        oem_override TEXT,
        ref_checked  INTEGER NOT NULL,
        chosen_brand TEXT,
        chosen_ref   TEXT,
        shop_url     TEXT,
        price_cents  INTEGER,
        updated_at   TEXT NOT NULL
    ) WITHOUT ROWID;

    CREATE TABLE custom_parts (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        zone       TEXT NOT NULL,
        diagram_id TEXT,
        name       TEXT NOT NULL,
        oem        TEXT,
        qty        INTEGER,
        side       TEXT,
        notes      TEXT NOT NULL
    );

    CREATE TABLE events (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        part_id    TEXT NOT NULL,
        kind       TEXT NOT NULL,
        date       TEXT NOT NULL,
        km         INTEGER,
        cost_cents INTEGER,
        brand      TEXT,
        ref        TEXT,
        note       TEXT NOT NULL,
        created_at TEXT NOT NULL
    );
    CREATE INDEX events_by_part ON events (part_id, date);

    CREATE TABLE pins (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        zone       TEXT NOT NULL,
        kind       TEXT NOT NULL,
        severity   INTEGER NOT NULL,
        px REAL NOT NULL, py REAL NOT NULL, pz REAL NOT NULL,
        nx REAL NOT NULL, ny REAL NOT NULL, nz REAL NOT NULL,
        title      TEXT NOT NULL,
        note       TEXT NOT NULL,
        status     TEXT NOT NULL,
        found_on   TEXT,
        size_mm    REAL,
        created_at TEXT NOT NULL
    );

    CREATE TABLE photos (
        id          TEXT PRIMARY KEY,
        target_type TEXT NOT NULL,
        target_id   TEXT,
        caption     TEXT NOT NULL,
        taken_on    TEXT,
        width       INTEGER NOT NULL,
        height      INTEGER NOT NULL,
        created_at  TEXT NOT NULL
    );
    CREATE INDEX photos_by_target ON photos (target_type, target_id);

    CREATE TABLE sessions (
        token_hash TEXT PRIMARY KEY,
        expires_at INTEGER NOT NULL
    ) WITHOUT ROWID;
",
    "
    CREATE TABLE purchases (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        part_id    TEXT,
        name       TEXT,
        kind       TEXT NOT NULL,
        brand      TEXT,
        ref        TEXT,
        shop       TEXT,
        url        TEXT,
        qty        INTEGER NOT NULL,
        unit_cents INTEGER,
        status     TEXT NOT NULL,
        bought_on  TEXT,
        note       TEXT NOT NULL,
        created_at TEXT NOT NULL
    );
    CREATE INDEX purchases_by_part ON purchases (part_id);

    -- legacy.rs converts old backups by the same rules.
    INSERT INTO purchases
        (part_id, kind, brand, ref, url, qty, unit_cents, status, bought_on, note, created_at)
    SELECT * FROM (
        SELECT e.part_id,
               CASE WHEN e.kind IN ('replaced', 'ordered') THEN 'part' ELSE 'other' END,
               e.brand, e.ref,
               CASE WHEN e.id = (
                   SELECT id FROM events WHERE part_id = e.part_id AND cost_cents > 0
                   ORDER BY date DESC, id DESC LIMIT 1
               ) THEN s.shop_url END,
               1, e.cost_cents, 'bought', e.date AS bought_on, e.note, e.created_at AS created_at
        FROM events e LEFT JOIN part_states s ON s.part_id = e.part_id
        WHERE e.cost_cents > 0
        UNION ALL
        SELECT s.part_id, 'part', s.chosen_brand, s.chosen_ref, s.shop_url, 1, s.price_cents,
               CASE WHEN s.status IN ('ordered', 'replaced') THEN 'bought' ELSE 'to_buy' END,
               CASE WHEN s.status IN ('ordered', 'replaced') THEN (
                   SELECT max(date) FROM events WHERE part_id = s.part_id AND kind = 'ordered'
               ) END,
               '', s.updated_at
        FROM part_states s
        WHERE (s.shop_url IS NOT NULL OR s.price_cents IS NOT NULL)
          AND NOT EXISTS (SELECT 1 FROM events WHERE part_id = s.part_id AND cost_cents > 0)
    ) ORDER BY created_at, part_id, bought_on;

    ALTER TABLE part_states DROP COLUMN shop_url;
    ALTER TABLE part_states DROP COLUMN price_cents;
",
    "
    -- Secrets live here: never part of a backup.
    CREATE TABLE settings (
        key   TEXT PRIMARY KEY,
        value TEXT NOT NULL
    ) WITHOUT ROWID;
",
    "
    -- Without a category a purchase falls under that of its part, see catalog.rs.
    ALTER TABLE purchases ADD COLUMN category TEXT;
    ALTER TABLE purchases ADD COLUMN optional INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE purchases ADD COLUMN choice TEXT;
",
];

#[derive(Clone)]
pub struct Db(pub(crate) Arc<Mutex<Connection>>);

impl Db {
    pub fn open(path: &Path, seed: &Seed) -> anyhow::Result<Self> {
        let mut conn =
            Connection::open(path).with_context(|| format!("cannot open {}", path.display()))?;
        conn.busy_timeout(Duration::from_secs(5))?;
        conn.pragma_update(None, "journal_mode", "WAL")?;
        conn.pragma_update(None, "synchronous", "NORMAL")?;
        conn.pragma_update(None, "foreign_keys", true)?;
        migrate(&mut conn, seed)?;
        Ok(Self(Arc::new(Mutex::new(conn))))
    }

    /// Runs `f` with the connection on the blocking pool. Transactions left open by
    /// an error or panic roll back when dropped, so a poisoned lock is still usable.
    pub async fn call<T, F>(&self, f: F) -> ApiResult<T>
    where
        T: Send + 'static,
        F: FnOnce(&mut Connection) -> ApiResult<T> + Send + 'static,
    {
        let conn = self.0.clone();
        tokio::task::spawn_blocking(move || {
            f(&mut conn.lock().unwrap_or_else(PoisonError::into_inner))
        })
        .await?
    }
}

fn migrate(conn: &mut Connection, seed: &Seed) -> anyhow::Result<()> {
    let version: u32 = conn.pragma_query_value(None, "user_version", |row| row.get(0))?;
    let pending = MIGRATIONS
        .get(version as usize..)
        .context("the database was written by a newer version of e46")?;
    let tx = conn.transaction()?;
    for sql in pending {
        tx.execute_batch(sql)?;
    }
    if version == 0 {
        seed::apply(&tx, seed).context("cannot apply seed.json")?;
    }
    tx.pragma_update(None, "user_version", MIGRATIONS.len() as u32)?;
    tx.commit()?;
    Ok(())
}

pub fn now() -> String {
    Utc::now().to_rfc3339_opts(SecondsFormat::Secs, true)
}

/// Defines a fieldless enum stored and serialised as fixed text.
macro_rules! text_enum {
    ($name:ident { $($variant:ident = $text:literal),+ $(,)? }) => {
        #[derive(Debug, Clone, Copy, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
        pub enum $name { $(#[serde(rename = $text)] $variant),+ }

        impl $name {
            #[allow(dead_code)]
            pub const ALL: &[Self] = &[$(Self::$variant),+];

            pub fn as_str(self) -> &'static str {
                match self { $(Self::$variant => $text),+ }
            }
        }

        impl rusqlite::ToSql for $name {
            fn to_sql(&self, to: rusqlite::types::Assign) -> rusqlite::Result<()> {
                self.as_str().to_sql(to)
            }
        }

        impl rusqlite::types::FromSql for $name {
            fn column_result(
                value: rusqlite::types::ValueRef<'_>,
            ) -> rusqlite::types::FromSqlResult<Self> {
                match value.as_str()? {
                    $($text => Ok(Self::$variant),)+
                    _ => Err(rusqlite::types::FromSqlError::InvalidType),
                }
            }
        }
    };
}
pub(crate) use text_enum;
