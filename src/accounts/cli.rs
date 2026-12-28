//! `e46 user ...` and `e46 copy ...`, for whoever has a shell on the server. Both work
//! while the server runs.

use std::{
    fs, io,
    os::unix::fs::PermissionsExt,
    path::{Path, PathBuf},
    sync::PoisonError,
};

use anyhow::{Context, anyhow, bail, ensure};
use rusqlite::{Connection, OpenFlags, OptionalExtension};

use super::store;
use crate::{config::var, error::ApiError};

const USAGE: &str = "usage:
  e46                          run the server
  e46 user add NAME [--admin]  create an account and print the link that sets its password
  e46 user reset NAME          print a link that sets a new password
  e46 user list
  e46 copy FOLDER              copy the data folder, safe while the server runs

E46_DATA is the data folder, E46_URL the address used in links.";

pub fn run(args: &[String], data_dir: &Path) -> anyhow::Result<()> {
    let args: Vec<&str> = args.iter().map(String::as_str).collect();
    match args[..] {
        ["user", "add", name] => add(data_dir, name, false),
        ["user", "add", name, "--admin"] | ["user", "add", "--admin", name] => {
            add(data_dir, name, true)
        }
        ["user", "reset", name] => reset(data_dir, name),
        ["user", "list"] => list(data_dir),
        ["copy", target] => copy(data_dir, Path::new(target)),
        ["help" | "--help" | "-h"] => {
            println!("{USAGE}");
            Ok(())
        }
        _ => bail!("{USAGE}"),
    }
}

fn plain(err: ApiError) -> anyhow::Error {
    anyhow!(err.message)
}

fn with_accounts<T>(
    data_dir: &Path,
    job: impl FnOnce(&Connection) -> anyhow::Result<T>,
) -> anyhow::Result<T> {
    ensure!(
        data_dir.is_dir(),
        "there is no data folder {}: set E46_DATA",
        data_dir.display()
    );
    let db = store::open(data_dir)?;
    let mut conn = db.0.lock().unwrap_or_else(PoisonError::into_inner);
    let tx = conn.transaction()?;
    let result = job(&tx)?;
    tx.commit()?;
    Ok(result)
}

fn print_link(path: &str) -> anyhow::Result<()> {
    let url = var("E46_URL")?.unwrap_or_else(|| "https://YOUR-DOMAIN".into());
    println!("Open this within 24 hours to set the password:");
    println!("{}{path}", url.trim_end_matches('/'));
    Ok(())
}

fn add(data_dir: &Path, name: &str, admin: bool) -> anyhow::Result<()> {
    let path = with_accounts(data_dir, |conn| {
        let id = store::create_user(conn, name, None, admin).map_err(plain)?;
        store::create_link(conn, Some(&id), "").map_err(plain)
    })?;
    print_link(&path)
}

fn reset(data_dir: &Path, name: &str) -> anyhow::Result<()> {
    let path = with_accounts(data_dir, |conn| {
        let id: String = conn
            .query_row(
                "SELECT id FROM users WHERE name_key = ?",
                [store::name_key(name)],
                |row| row.get(0),
            )
            .optional()?
            .with_context(|| format!("no account {name:?}"))?;
        store::create_link(conn, Some(&id), "").map_err(plain)
    })?;
    print_link(&path)
}

fn list(data_dir: &Path) -> anyhow::Result<()> {
    with_accounts(data_dir, |conn| {
        let mut users =
            conn.prepare("SELECT id, name, admin, disabled FROM users ORDER BY name")?;
        let mut rows = users.query([])?;
        while let Some(row) = rows.next()? {
            let (id, name): (String, String) = (row.get(0)?, row.get(1)?);
            let admin = if row.get(2)? { "  admin" } else { "" };
            let disabled = if row.get(3)? { "  disabled" } else { "" };
            println!("{name}  users/{id}{admin}{disabled}");
        }
        Ok(())
    })
}

/// Databases go through SQLite, which gives a consistent copy including what is still
/// in the -wal file. Everything else is written once and never changed.
fn copy(data_dir: &Path, target: &Path) -> anyhow::Result<()> {
    let source = data_dir
        .canonicalize()
        .with_context(|| format!("no data folder {}", data_dir.display()))?;
    fs::create_dir_all(target).with_context(|| format!("cannot create {}", target.display()))?;
    let target = target.canonicalize()?;
    ensure!(
        !target.starts_with(&source),
        "the copy must not be inside the data folder"
    );
    ensure!(
        fs::read_dir(&target)?.next().is_none(),
        "{} is not empty",
        target.display()
    );
    let mut files = 0;
    copy_folder(&source, &target, &mut files)?;
    println!("{files} files copied to {}", target.display());
    Ok(())
}

fn copy_folder(source: &Path, target: &Path, files: &mut u32) -> anyhow::Result<()> {
    fs::set_permissions(target, fs::Permissions::from_mode(0o700))?;
    let mut entries: Vec<PathBuf> = fs::read_dir(source)?
        .map(|entry| Ok(entry?.path()))
        .collect::<io::Result<_>>()?;
    // Databases first: a photo added meanwhile is then an unused file, not a missing one.
    entries.sort_by_key(|path| path.is_dir());
    for path in entries {
        let name = path.file_name().unwrap_or_default().to_string_lossy();
        if name.starts_with('.') || name.ends_with(".db-wal") || name.ends_with(".db-shm") {
            continue;
        }
        let to = target.join(&*name);
        if path.is_dir() {
            fs::create_dir(&to)?;
            copy_folder(&path, &to, files)?;
            continue;
        }
        if name.ends_with(".db") {
            let to = to.to_str().context("the path is not valid UTF-8")?;
            Connection::open_with_flags(&path, OpenFlags::SQLITE_OPEN_READ_WRITE)
                .and_then(|conn| conn.execute("VACUUM INTO ?", [to]))
                .with_context(|| format!("cannot copy {}", path.display()))?;
            fs::set_permissions(to, fs::Permissions::from_mode(0o600))?;
        } else {
            match fs::copy(&path, &to) {
                // Deleted in the app since the folder was listed.
                Err(err) if err.kind() == io::ErrorKind::NotFound => continue,
                copied => copied.with_context(|| format!("cannot copy {}", path.display()))?,
            };
        }
        *files += 1;
    }
    Ok(())
}
