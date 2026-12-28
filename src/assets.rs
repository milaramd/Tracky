use std::{borrow::Cow, fs, io, path::Path};

use anyhow::Context;
use axum::{
    body::{Body, Bytes},
    http::{HeaderMap, Method, StatusCode, Uri, header},
    response::{IntoResponse, Response},
};
use rust_embed::{Embed, EmbeddedFile};
use sha2::{Digest, Sha256};

use crate::error::ApiError;

#[derive(Embed)]
#[folder = "static/"]
struct Static;

#[derive(Embed)]
#[folder = "data/"]
struct Data;

/// Weak, because the compression layer may change the bytes on the wire.
pub struct Etag(String);

impl Etag {
    pub fn of(content: &[u8]) -> Self {
        Self::from_hash(&Sha256::digest(content))
    }

    fn from_hash(hash: &[u8]) -> Self {
        Self(format!("W/\"{}\"", hex::encode(&hash[..16])))
    }

    pub fn matches(&self, headers: &HeaderMap) -> bool {
        let opaque = self.0.trim_start_matches("W/");
        headers
            .get_all(header::IF_NONE_MATCH)
            .iter()
            .filter_map(|value| value.to_str().ok())
            .flat_map(|value| value.split(','))
            .map(str::trim)
            .any(|tag| tag == "*" || tag.trim_start_matches("W/") == opaque)
    }
}

/// `name` from the data directory if present there, otherwise the embedded copy.
pub fn data_file(data_dir: &Path, name: &str) -> anyhow::Result<Option<Vec<u8>>> {
    let path = data_dir.join(name);
    match fs::read(&path) {
        Ok(content) => Ok(Some(content)),
        Err(err) if err.kind() == io::ErrorKind::NotFound => {
            Ok(Data::get(name).map(|file| file.data.into_owned()))
        }
        Err(err) => Err(err).with_context(|| format!("cannot read {}", path.display())),
    }
}

/// The embedded copy, whatever the data directory holds.
pub fn builtin_data(name: &str) -> Option<Cow<'static, [u8]>> {
    Data::get(name).map(|file| file.data)
}

/// A file of the frontend.
pub fn builtin(path: &str) -> Option<Cow<'static, [u8]>> {
    Static::get(path).map(|file| file.data)
}

/// Serves content the browser may keep but has to revalidate.
pub fn revalidated(
    headers: &HeaderMap,
    etag: &Etag,
    content_type: &str,
    content: Bytes,
) -> Response {
    let caching = [
        (header::ETAG, etag.0.as_str()),
        (header::CACHE_CONTROL, "no-cache"),
    ];
    if etag.matches(headers) {
        (StatusCode::NOT_MODIFIED, caching).into_response()
    } else {
        (
            caching,
            [(header::CONTENT_TYPE, content_type)],
            Body::from(content),
        )
            .into_response()
    }
}

/// Router fallback: every path without a route is looked up in `static/`.
pub async fn serve(method: Method, uri: Uri, headers: HeaderMap) -> Result<Response, ApiError> {
    let path = match uri.path().trim_start_matches('/') {
        "" => "index.html",
        path => path,
    };
    if !matches!(method, Method::GET | Method::HEAD) {
        return Err(ApiError::not_found("not found"));
    }
    file(path, &headers)
}

pub fn file(path: &str, headers: &HeaderMap) -> Result<Response, ApiError> {
    let EmbeddedFile { data, metadata } =
        Static::get(path).ok_or_else(|| ApiError::not_found("not found"))?;
    let content = match data {
        Cow::Borrowed(data) => Bytes::from_static(data),
        Cow::Owned(data) => data.into(),
    };
    Ok(revalidated(
        headers,
        &Etag::from_hash(&metadata.sha256_hash()),
        &content_type(path),
        content,
    ))
}

fn content_type(path: &str) -> Cow<'static, str> {
    match path.rsplit_once('.').map(|(_, extension)| extension) {
        Some("glb") => "model/gltf-binary".into(),
        Some("js" | "mjs") => "text/javascript; charset=utf-8".into(),
        Some("webmanifest") => "application/manifest+json".into(),
        Some("woff2") => "font/woff2".into(),
        _ => {
            let mime = mime_guess::from_path(path).first_or_octet_stream();
            if mime.type_() == "text" {
                format!("{mime}; charset=utf-8").into()
            } else {
                mime.to_string().into()
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn content_types() {
        assert_eq!(content_type("models/body.glb"), "model/gltf-binary");
        assert_eq!(content_type("a.js"), "text/javascript; charset=utf-8");
        assert_eq!(content_type("index.html"), "text/html; charset=utf-8");
        assert_eq!(content_type("a.woff2"), "font/woff2");
        assert_eq!(content_type("icon.svg"), "image/svg+xml");
    }

    #[test]
    fn etag_lists_match_weakly() {
        let etag = Etag::of(b"x");
        let mut headers = HeaderMap::new();
        assert!(!etag.matches(&headers));
        let strong = etag.0.trim_start_matches("W/");
        headers.insert(
            header::IF_NONE_MATCH,
            format!("\"other\", {strong}").parse().unwrap(),
        );
        assert!(etag.matches(&headers));
    }
}
