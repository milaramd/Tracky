use std::{
    fs, io,
    path::{Path, PathBuf},
};

/// How much an account may store, over all its cars. Local mode has no limit.
pub struct Quota {
    pub dir: PathBuf,
    pub max: u64,
}

/// Files that vanish meanwhile count as nothing.
pub fn size_of(dir: &Path) -> io::Result<u64> {
    let found = |err: io::Error| match err.kind() {
        io::ErrorKind::NotFound => Ok(0),
        _ => Err(err),
    };
    let entries = match fs::read_dir(dir) {
        Ok(entries) => entries,
        Err(err) => return found(err),
    };
    let mut size = 0;
    for entry in entries {
        let entry = entry?;
        size += match entry.metadata() {
            Ok(meta) if meta.is_dir() => size_of(&entry.path())?,
            Ok(meta) => meta.len(),
            Err(err) => found(err)?,
        };
    }
    Ok(size)
}

pub fn megabytes(bytes: u64) -> String {
    format!("{} MB", bytes.div_ceil(1024 * 1024))
}
