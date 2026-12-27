#![allow(dead_code)] // each test binary uses a different part

use std::{fs, io::Cursor, path::Path};

use axum::{
    Router,
    body::{Body, Bytes},
    http::{HeaderMap, Method, Request, StatusCode, header},
};
use e46::{
    app,
    config::{Config, EbayConfig},
};
use exif::{Field, In, Rational, Tag, Value as ExifValue, experimental::Writer};
use http_body_util::BodyExt;
use image::{ExtendedColorType, ImageFormat, Rgb, RgbImage, codecs::jpeg::JpegEncoder};
use serde_json::{Value, json};
use tempfile::TempDir;
use tower::ServiceExt;

pub const PART: &str = "31-arm/1";

pub struct TestApp {
    router: Router,
    pub dir: TempDir,
}

pub struct Reply {
    pub status: StatusCode,
    pub headers: HeaderMap,
    pub body: Bytes,
}

impl Reply {
    #[track_caller]
    pub fn json(&self) -> Value {
        serde_json::from_slice(&self.body)
            .unwrap_or_else(|_| panic!("{}: {:?}", self.status, self.body))
    }

    #[track_caller]
    pub fn ok(self) -> Value {
        assert!(self.status.is_success(), "{}: {:?}", self.status, self.body);
        self.json()
    }

    #[track_caller]
    pub fn fails(&self, status: StatusCode) -> String {
        assert_eq!(self.status, status, "{:?}", self.body);
        self.json()["error"]
            .as_str()
            .expect("an error message")
            .to_owned()
    }

    pub fn header(&self, name: &str) -> &str {
        self.headers.get(name).map_or("", |v| v.to_str().unwrap())
    }
}

impl TestApp {
    pub fn new() -> Self {
        Self::with_password(None)
    }

    pub fn with_password(password: Option<&str>) -> Self {
        let dir = tempfile::tempdir().unwrap();
        let catalog = json!({"car": {}, "categories": [{"mg": "31", "name": "Front axle", "diagrams": [
            {"id": "31-arm", "name": "Arms", "zone": "control-arm-front", "parts": [
                {"id": "31-arm/1", "pos": "1", "name": "Arm, left"},
                {"id": "31-arm/2", "pos": "2", "name": "Arm, right"},
            ]},
        ]}]});
        let seed = json!({
            "car": {"km": 290000, "name": "Test"},
            "part_states": [{"part_id": "31-arm/2", "status": "todo", "priority": 2, "note": null}],
            "custom_parts": [],
            "pins": [],
        });
        fs::write(dir.path().join("catalog.json"), catalog.to_string()).unwrap();
        fs::write(dir.path().join("seed.json"), seed.to_string()).unwrap();
        Self::start(dir, password)
    }

    /// On whatever the directory contains.
    pub fn start(dir: TempDir, password: Option<&str>) -> Self {
        Self {
            router: build(dir.path(), password, EbayConfig::default()),
            dir,
        }
    }

    /// Same data directory, new process.
    pub fn restart(&mut self, password: Option<&str>) {
        self.router = build(self.dir.path(), password, EbayConfig::default());
    }

    pub fn restart_with_ebay(&mut self, ebay: EbayConfig) {
        self.router = build(self.dir.path(), None, ebay);
    }

    pub async fn send(&self, request: Request<Body>) -> Reply {
        let response = self.router.clone().oneshot(request).await.unwrap();
        let (parts, body) = response.into_parts();
        Reply {
            status: parts.status,
            headers: parts.headers,
            body: body.collect().await.unwrap().to_bytes(),
        }
    }

    pub async fn get(&self, uri: &str) -> Reply {
        self.send(Request::get(uri).body(Body::empty()).unwrap())
            .await
    }

    pub async fn delete(&self, uri: &str) -> Reply {
        self.send(Request::delete(uri).body(Body::empty()).unwrap())
            .await
    }

    pub async fn json(&self, method: Method, uri: &str, body: Value) -> Reply {
        let request = Request::builder()
            .method(method)
            .uri(uri)
            .header(header::CONTENT_TYPE, "application/json")
            .body(body.to_string().into())
            .unwrap();
        self.send(request).await
    }

    pub async fn post(&self, uri: &str, body: Value) -> Reply {
        self.json(Method::POST, uri, body).await
    }

    pub async fn put(&self, uri: &str, body: Value) -> Reply {
        self.json(Method::PUT, uri, body).await
    }

    pub async fn patch(&self, uri: &str, body: Value) -> Reply {
        self.json(Method::PATCH, uri, body).await
    }

    pub async fn state(&self) -> Value {
        self.get("/api/state").await.ok()
    }

    /// Files first, fields last: the order must not matter.
    pub async fn upload(&self, fields: &[(&str, &str)], files: &[&[u8]]) -> Reply {
        const BOUNDARY: &str = "e46-test-boundary";
        let mut body = Vec::new();
        for file in files {
            body.extend_from_slice(
                format!(
                    "--{BOUNDARY}\r\nContent-Disposition: form-data; name=\"file\"; \
                     filename=\"photo.jpg\"\r\nContent-Type: image/jpeg\r\n\r\n"
                )
                .as_bytes(),
            );
            body.extend_from_slice(file);
            body.extend_from_slice(b"\r\n");
        }
        for (name, value) in fields {
            body.extend_from_slice(
                format!(
                    "--{BOUNDARY}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n\
                     {value}\r\n"
                )
                .as_bytes(),
            );
        }
        body.extend_from_slice(format!("--{BOUNDARY}--\r\n").as_bytes());
        let request = Request::post("/api/photos")
            .header(
                header::CONTENT_TYPE,
                format!("multipart/form-data; boundary={BOUNDARY}"),
            )
            .body(body.into())
            .unwrap();
        self.send(request).await
    }

    pub async fn import(&self, uri: &str, archive: impl Into<Body>) -> Reply {
        let request = Request::post(uri)
            .header(header::CONTENT_TYPE, "application/zip")
            .body(archive.into())
            .unwrap();
        self.send(request).await
    }

    pub async fn part_status(&self, part_id: &str) -> Value {
        self.state().await["parts"][part_id]["status"].clone()
    }

    /// Names in `photos/` and `thumbs/`, sorted.
    pub fn stored_files(&self) -> Vec<String> {
        let mut names = Vec::new();
        for dir in ["photos", "thumbs"] {
            for entry in fs::read_dir(self.dir.path().join(dir)).unwrap() {
                let name = entry.unwrap().file_name().into_string().unwrap();
                names.push(format!("{dir}/{name}"));
            }
        }
        names.sort();
        names
    }
}

fn build(dir: &Path, password: Option<&str>, ebay: EbayConfig) -> Router {
    app::build(Config {
        bind: "127.0.0.1:0".parse().unwrap(),
        data_dir: dir.to_owned(),
        password: password.map(Into::into),
        secure_cookie: false,
        allow_open: false,
        ebay,
    })
    .unwrap()
}

/// Left half red, right half blue.
pub fn two_tone(width: u32, height: u32) -> RgbImage {
    RgbImage::from_fn(width, height, |x, _| {
        if x < width / 2 {
            Rgb([220, 20, 20])
        } else {
            Rgb([20, 20, 220])
        }
    })
}

pub fn jpeg(width: u32, height: u32) -> Vec<u8> {
    let mut out = Vec::new();
    JpegEncoder::new_with_quality(&mut out, 90)
        .encode(
            &two_tone(width, height),
            width,
            height,
            ExtendedColorType::Rgb8,
        )
        .unwrap();
    out
}

pub fn png(width: u32, height: u32) -> Vec<u8> {
    let mut out = Cursor::new(Vec::new());
    two_tone(width, height)
        .write_to(&mut out, ImageFormat::Png)
        .unwrap();
    out.into_inner()
}

/// A phone photo: stored sideways (orientation 6), dated and geotagged.
pub fn phone_jpeg(width: u32, height: u32) -> Vec<u8> {
    let field = |tag, value| Field {
        tag,
        ifd_num: In::PRIMARY,
        value,
    };
    let degrees = |d| {
        ExifValue::Rational(vec![
            Rational { num: d, denom: 1 },
            Rational { num: 21, denom: 1 },
            Rational { num: 30, denom: 1 },
        ])
    };
    let fields = [
        field(Tag::Orientation, ExifValue::Short(vec![6])),
        field(
            Tag::DateTimeOriginal,
            ExifValue::Ascii(vec![b"2024:05:17 18:30:00".to_vec()]),
        ),
        field(Tag::GPSLatitudeRef, ExifValue::Ascii(vec![b"N".to_vec()])),
        field(Tag::GPSLatitude, degrees(41)),
        field(Tag::GPSLongitudeRef, ExifValue::Ascii(vec![b"E".to_vec()])),
        field(Tag::GPSLongitude, degrees(2)),
    ];
    let mut writer = Writer::new();
    for field in &fields {
        writer.push_field(field);
    }
    let mut tiff = Cursor::new(Vec::new());
    writer.write(&mut tiff, false).unwrap();

    let mut payload = b"Exif\0\0".to_vec();
    payload.extend(tiff.into_inner());
    let plain = jpeg(width, height);
    let mut out = plain[..2].to_vec();
    out.extend([0xff, 0xe1]);
    out.extend(u16::try_from(payload.len() + 2).unwrap().to_be_bytes());
    out.extend(payload);
    out.extend(&plain[2..]);
    out
}
