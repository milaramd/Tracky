-- The schema of version 3 as found in a database of app 1.2, before categories.
CREATE TABLE car (
        id   INTEGER PRIMARY KEY CHECK (id = 1),
        data TEXT NOT NULL
    );
CREATE TABLE part_states (
        part_id      TEXT PRIMARY KEY,
        status       TEXT NOT NULL,
        priority     INTEGER NOT NULL,
        note         TEXT NOT NULL,
        oem_override TEXT,
        ref_checked  INTEGER NOT NULL,
        chosen_brand TEXT,
        chosen_ref   TEXT,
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
CREATE TABLE settings (
        key   TEXT PRIMARY KEY,
        value TEXT NOT NULL
    ) WITHOUT ROWID;
INSERT INTO car (id, data) VALUES (1, '{}');
PRAGMA user_version = 3;
