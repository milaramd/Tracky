use std::{env, net::SocketAddr, path::PathBuf};

use anyhow::{Context, bail};

const DEFAULT_BIND: &str = "127.0.0.1:8046";
const DEFAULT_DATA: &str = "./data-dir";

pub struct Config {
    pub bind: SocketAddr,
    pub data_dir: PathBuf,
    pub password: Option<String>,
    pub secure_cookie: bool,
    pub allow_open: bool,
    pub ebay: EbayConfig,
}

#[derive(Clone)]
pub struct EbayConfig {
    pub url: String,
    /// Client id and secret, used instead of the stored ones.
    pub keys: Option<(String, String)>,
}

impl Default for EbayConfig {
    fn default() -> Self {
        Self {
            url: "https://api.ebay.com".into(),
            keys: None,
        }
    }
}

impl Config {
    pub fn from_env() -> anyhow::Result<Self> {
        let bind = var("E46_BIND")?.unwrap_or_else(|| DEFAULT_BIND.into());
        Ok(Self {
            bind: bind
                .parse()
                .with_context(|| format!("E46_BIND must be ip:port, got {bind:?}"))?,
            data_dir: data_dir()?,
            password: var("E46_PASSWORD")?,
            secure_cookie: flag("E46_SECURE_COOKIE")?,
            allow_open: flag("E46_ALLOW_OPEN")?,
            ebay: EbayConfig {
                keys: match (var("E46_EBAY_ID")?, var("E46_EBAY_SECRET")?) {
                    (Some(id), Some(secret)) => Some((id, secret)),
                    (None, None) => None,
                    _ => bail!("set both E46_EBAY_ID and E46_EBAY_SECRET, or neither"),
                },
                ..EbayConfig::default()
            },
        })
    }

    /// Refuses to expose an unprotected instance beyond this machine.
    pub fn check_exposure(&self) -> anyhow::Result<()> {
        if !self.bind.ip().is_loopback() && self.password.is_none() && !self.allow_open {
            bail!(
                "refusing to listen on {} without a password: set E46_PASSWORD, \
                 or E46_ALLOW_OPEN=1 if something else protects it",
                self.bind
            );
        }
        Ok(())
    }
}

pub fn data_dir() -> anyhow::Result<PathBuf> {
    Ok(var("E46_DATA")?
        .unwrap_or_else(|| DEFAULT_DATA.into())
        .into())
}

/// An empty variable counts as unset.
pub fn var(name: &str) -> anyhow::Result<Option<String>> {
    match env::var(name) {
        Ok(value) => Ok(Some(value).filter(|v| !v.is_empty())),
        Err(env::VarError::NotPresent) => Ok(None),
        Err(err) => Err(err).with_context(|| name.to_owned()),
    }
}

pub fn flag(name: &str) -> anyhow::Result<bool> {
    match var(name)?.as_deref() {
        None | Some("0" | "false") => Ok(false),
        Some("1" | "true") => Ok(true),
        Some(other) => bail!("{name} must be 0 or 1, got {other:?}"),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn config(bind: &str, password: Option<&str>, allow_open: bool) -> Config {
        Config {
            bind: bind.parse().unwrap(),
            data_dir: PathBuf::new(),
            password: password.map(Into::into),
            secure_cookie: false,
            allow_open,
            ebay: EbayConfig::default(),
        }
    }

    #[test]
    fn open_instances_stay_on_loopback() {
        assert!(config("127.0.0.1:1", None, false).check_exposure().is_ok());
        assert!(config("[::1]:1", None, false).check_exposure().is_ok());
        assert!(config("0.0.0.0:1", None, false).check_exposure().is_err());
        assert!(
            config("0.0.0.0:1", Some("x"), false)
                .check_exposure()
                .is_ok()
        );
        assert!(config("0.0.0.0:1", None, true).check_exposure().is_ok());
    }
}
