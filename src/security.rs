use axum::{
    extract::Request,
    http::{HeaderValue, Method, StatusCode, Uri, header, uri::Authority},
    middleware::Next,
    response::Response,
};

use crate::error::ApiError;

const CSP: &str = "default-src 'self'; img-src 'self' blob: data:; \
    style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self' blob:; \
    worker-src 'self' blob:; base-uri 'self'; form-action 'self'; frame-ancestors 'none'";

const HEADERS: [(&str, &str); 5] = [
    ("content-security-policy", CSP),
    ("x-content-type-options", "nosniff"),
    ("x-frame-options", "DENY"),
    ("referrer-policy", "same-origin"),
    ("cross-origin-resource-policy", "same-origin"),
];

pub async fn set_headers(req: Request, next: Next) -> Response {
    let is_api = req.uri().path().starts_with("/api/");
    let mut response = next.run(req).await;
    let headers = response.headers_mut();
    for (name, value) in HEADERS {
        headers.insert(name, HeaderValue::from_static(value));
    }
    if is_api {
        headers
            .entry(header::CACHE_CONTROL)
            .or_insert(HeaderValue::from_static("no-store"));
    }
    response
}

/// Rejects cross-site writes. Clients that send no Origin (curl) are let through:
/// browsers always send it with the methods concerned.
pub async fn check_origin(req: Request, next: Next) -> Result<Response, ApiError> {
    let safe = matches!(*req.method(), Method::GET | Method::HEAD | Method::OPTIONS);
    if !safe
        && let Some(origin) = req.headers().get(header::ORIGIN)
        && !matches_host(origin, host(&req))
    {
        return Err(ApiError::new(
            StatusCode::FORBIDDEN,
            "Origin does not match Host (behind a proxy, forward the original Host header)",
        ));
    }
    Ok(next.run(req).await)
}

/// HTTP/2 carries the host in the request URI instead of a header.
fn host(req: &Request) -> Option<&str> {
    match req.headers().get(header::HOST) {
        Some(host) => host.to_str().ok(),
        None => req.uri().authority().map(Authority::as_str),
    }
}

/// `site` is an origin itself, like `https://car.example`.
pub fn same_origin(origin: &HeaderValue, site: &str) -> bool {
    let parts = |text: &str| {
        let uri: Uri = text.parse().ok()?;
        Some((uri.scheme_str()?.to_owned(), uri.authority()?.to_string()))
    };
    match parts(site) {
        Some((scheme, host)) => {
            matches_host(origin, Some(&host))
                && origin
                    .to_str()
                    .is_ok_and(|origin| origin.starts_with(&format!("{scheme}://")))
        }
        None => false,
    }
}

pub fn is_origin(text: &str) -> bool {
    HeaderValue::from_str(text).is_ok_and(|value| same_origin(&value, text))
        && text.matches('/').count() == 2
}

fn matches_host(origin: &HeaderValue, host: Option<&str>) -> bool {
    let parsed = || {
        let origin: Uri = origin.to_str().ok()?.parse().ok()?;
        let default_port = match origin.scheme_str()? {
            "http" => 80,
            "https" => 443,
            _ => return None,
        };
        let host: Authority = host?.parse().ok()?;
        let origin = origin.authority()?;
        Some(
            origin.host().eq_ignore_ascii_case(host.host())
                && origin.port_u16().unwrap_or(default_port)
                    == host.port_u16().unwrap_or(default_port),
        )
    };
    parsed().unwrap_or(false)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn check(origin: &'static str, host: &str) -> bool {
        matches_host(&HeaderValue::from_static(origin), Some(host))
    }

    #[test]
    fn origin_against_host() {
        assert!(check("http://localhost:8046", "localhost:8046"));
        assert!(check("https://car.example", "Car.Example"));
        assert!(check("https://car.example", "car.example:443"));
        assert!(!check("https://car.example", "car.example:8443"));
        assert!(!check("https://evil.example", "car.example"));
        assert!(!check("null", "car.example"));
        assert!(!matches_host(&HeaderValue::from_static("http://a"), None));
    }

    #[test]
    fn configured_site() {
        let same = |origin| same_origin(&HeaderValue::from_static(origin), "https://car.example");
        assert!(same("https://car.example"));
        assert!(same("https://car.example:443"));
        assert!(!same("http://car.example"));
        assert!(!same("https://car.example.evil"));
        assert!(!same("null"));
        assert!(is_origin("https://car.example"));
        for bad in [
            "car.example",
            "https://car.example/app",
            "ftp://car.example",
            "",
        ] {
            assert!(!is_origin(bad), "{bad}");
        }
    }
}
