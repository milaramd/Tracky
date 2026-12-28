mod common;

use std::io::{Cursor, Read, Write};

use axum::http::StatusCode;
use common::{PART, TestApp, jpeg, phone_jpeg};
use serde_json::{Value, json};
use zip::{ZipArchive, ZipWriter, write::SimpleFileOptions};

const IMPORT: &str = "/api/import?confirm=replace";

async fn filled() -> TestApp {
    let app = TestApp::new();
    app.put("/api/parts/31-arm/2", json!({"status": "watch"}))
        .await
        .ok();
    app.post(
        "/api/custom-parts",
        json!({"zone": "radio", "name": "Module"}),
    )
    .await
    .ok();
    let pin = app
        .post(
            "/api/pins",
            json!({"zone": "hood", "kind": "dent", "pos": [0.1, 1, 2], "normal": [0, 1, 0]}),
        )
        .await
        .ok();
    app.post(
        "/api/events",
        json!({"part_id": PART, "kind": "replaced", "date": "2026-01-20", "km": 291_000, "ref": "R1"}),
    )
    .await
    .ok();
    app.post(
        "/api/purchases",
        json!({"part_id": "31-arm/2", "status": "bought", "bought_on": null, "unit_cents": 4550,
               "category": "Upgrades", "optional": true, "choice": "Arms"}),
    )
    .await
    .ok();
    app.upload(
        &[
            ("target_type", "pin"),
            ("target_id", &pin["id"].to_string()),
        ],
        &[&phone_jpeg(80, 40), &jpeg(50, 50)],
    )
    .await
    .ok();
    app
}

fn zip(entries: &[(&str, &[u8])]) -> Vec<u8> {
    let mut zip = ZipWriter::new(Cursor::new(Vec::new()));
    for (name, content) in entries {
        zip.start_file(*name, SimpleFileOptions::default()).unwrap();
        zip.write_all(content).unwrap();
    }
    zip.finish().unwrap().into_inner()
}

fn manifest() -> Value {
    json!({
        "format": "e46-backup", "version": 1, "car": {"km": 1}, "parts": {},
        "custom_parts": [], "pins": [], "photos": [], "events": [],
    })
}

#[tokio::test]
async fn round_trip() {
    let source = filled().await;
    let state = source.state().await;
    let events = source.get("/api/events").await.ok();
    let export = source.get("/api/export").await;
    assert_eq!(export.header("content-type"), "application/zip");
    assert!(
        export
            .header("content-disposition")
            .contains("attachment; filename=\"e46-backup-")
    );

    let target = TestApp::new();
    target
        .upload(&[("target_type", "car")], &[&jpeg(10, 10)])
        .await
        .ok();
    let result = target.import(IMPORT, export.body.clone()).await.ok();
    assert_eq!(result["imported"]["photos"], 2);
    assert_eq!(result["imported"]["purchases"], 1);

    assert_eq!(target.state().await, state);
    assert_eq!(target.get("/api/events").await.ok(), events);
    assert_eq!(target.stored_files(), source.stored_files());
    for photo in state["photos"].as_array().unwrap() {
        let uri = format!("/photos/{}.jpg", photo["id"].as_str().unwrap());
        assert_eq!(target.get(&uri).await.body, source.get(&uri).await.body);
    }

    // New rows continue after the restored ids.
    let part = target
        .post("/api/custom-parts", json!({"zone": "radio", "name": "B"}))
        .await
        .ok();
    assert_ne!(part["id"], state["custom_parts"][0]["id"]);
}

#[tokio::test]
async fn export_has_the_documented_layout() {
    let app = filled().await;
    let export = app.get("/api/export").await.body;
    let mut archive = ZipArchive::new(Cursor::new(export)).unwrap();
    let mut json = String::new();
    archive
        .by_name("backup.json")
        .unwrap()
        .read_to_string(&mut json)
        .unwrap();
    let backup: Value = serde_json::from_str(&json).unwrap();
    assert_eq!(backup["events"].as_array().unwrap().len(), 1);
    for photo in backup["photos"].as_array().unwrap() {
        let name = format!("photos/{}.jpg", photo["id"].as_str().unwrap());
        assert!(archive.by_name(&name).is_ok(), "{name}");
    }
}

#[tokio::test]
async fn import_needs_confirmation() {
    let app = TestApp::new();
    let archive = zip(&[("backup.json", manifest().to_string().as_bytes())]);
    for uri in ["/api/import", "/api/import?confirm=yes"] {
        app.import(uri, archive.clone())
            .await
            .fails(StatusCode::BAD_REQUEST);
    }
    assert_eq!(app.state().await["car"]["km"], 290_000);
    app.import(IMPORT, archive).await.ok();
    assert_eq!(app.state().await["car"], json!({"km": 1}));
}

#[tokio::test]
async fn hostile_archives_change_nothing() {
    let app = filled().await;
    let before = app.state().await;
    let valid = manifest().to_string();
    let valid = valid.as_bytes();

    let with_photo = |id: &str| {
        let mut manifest = manifest();
        manifest["photos"] = json!([{
            "id": id, "target_type": "car", "width": 1, "height": 1, "created_at": "2026-01-01",
        }]);
        manifest.to_string()
    };
    let traversal = with_photo("../../../evil");
    let missing = with_photo("0011223344556677");
    let mut bad_event = manifest();
    bad_event["events"] = json!([{"id": 1, "part_id": PART, "kind": "sold"}]);
    let bad_event = bad_event.to_string();
    let with_purchase = |purchase: Value| {
        let mut manifest = manifest();
        manifest["purchases"] = json!([purchase]);
        manifest.to_string()
    };
    let bad_purchase =
        with_purchase(json!({"id": 1, "name": "Oil", "qty": 0, "created_at": "2026-01-01"}));
    let bad_part = with_purchase(json!({"id": 1, "part_id": "a b", "created_at": "2026-01-01"}));
    let bomb = vec![b' '; 65 * 1024 * 1024];

    for (name, archive) in [
        ("not a zip", b"hello".to_vec()),
        ("no manifest", zip(&[("photos/x.jpg", b"")])),
        (
            "parent directory",
            zip(&[("backup.json", valid), ("../evil.txt", b"x")]),
        ),
        (
            "nested parent directory",
            zip(&[("backup.json", valid), ("photos/../../evil.txt", b"x")]),
        ),
        (
            "absolute path",
            zip(&[("backup.json", valid), ("/tmp/evil.txt", b"x")]),
        ),
        (
            "backslashes",
            zip(&[("backup.json", valid), ("..\\evil.txt", b"x")]),
        ),
        (
            "traversal in a photo id",
            zip(&[("backup.json", traversal.as_bytes())]),
        ),
        ("missing photo", zip(&[("backup.json", missing.as_bytes())])),
        (
            "invalid event",
            zip(&[("backup.json", bad_event.as_bytes())]),
        ),
        (
            "invalid purchase",
            zip(&[("backup.json", bad_purchase.as_bytes())]),
        ),
        (
            "purchase for an impossible part",
            zip(&[("backup.json", bad_part.as_bytes())]),
        ),
        ("bomb", zip(&[("backup.json", &bomb)])),
    ] {
        let reply = app.import(IMPORT, archive).await;
        assert!(reply.status.is_client_error(), "{name}: {}", reply.status);
        assert_eq!(app.state().await, before, "{name}");
    }
    assert!(!app.dir.path().join("../evil.txt").exists());
    assert_eq!(app.stored_files().len(), 4);
}

/// Version 1 kept prices on parts and events, and had no purchases.
#[tokio::test]
async fn old_backups_are_converted() {
    let app = filled().await;
    let mut old = manifest();
    old["parts"] = json!({
        PART: {"status": "replaced", "shop_url": "https://a.example/1", "price_cents": 9999,
               "updated_at": "2026-03-01T00:00:00Z"},
        "31-arm/2": {"status": "watch", "price_cents": 5000, "chosen_brand": "Meyle",
                     "updated_at": "2026-02-01T00:00:00Z"},
    });
    old["events"] = json!([{"id": 7, "part_id": PART, "kind": "replaced", "date": "2026-01-20",
        "cost_cents": 8800, "created_at": "2026-01-21T00:00:00Z"}]);
    let archive = zip(&[("backup.json", old.to_string().as_bytes())]);
    let result = app.import(IMPORT, archive).await.ok();
    assert_eq!(result["imported"]["purchases"], 2);

    let purchases = app.get("/api/purchases").await.ok();
    assert_eq!(purchases[0]["part_id"], "31-arm/2");
    assert_eq!(purchases[0]["status"], "to_buy");
    assert_eq!(purchases[0]["brand"], "Meyle");
    assert_eq!(purchases[0]["unit_cents"], 5000);
    assert_eq!(purchases[1]["part_id"], PART);
    assert_eq!(purchases[1]["unit_cents"], 8800);
    assert_eq!(purchases[1]["bought_on"], "2026-01-20");
    assert_eq!(purchases[1]["url"], "https://a.example/1");
    assert_eq!(app.part_status("31-arm/2").await, "watch");

    old["parts"][PART]["price_cents"] = json!(-1);
    let archive = zip(&[("backup.json", old.to_string().as_bytes())]);
    app.import(IMPORT, archive)
        .await
        .fails(StatusCode::BAD_REQUEST);

    let mut newer = manifest();
    newer["version"] = json!(4);
    let archive = zip(&[("backup.json", newer.to_string().as_bytes())]);
    app.import(IMPORT, archive)
        .await
        .fails(StatusCode::BAD_REQUEST);
}

/// Version 2 had purchases, but nothing to sort them by.
#[tokio::test]
async fn backups_without_categories_are_read() {
    let app = filled().await;
    let mut old = manifest();
    old["version"] = json!(2);
    old["purchases"] = json!([{"id": 3, "part_id": PART, "name": null, "kind": "part", "qty": 2,
        "unit_cents": 1000, "status": "to_buy", "note": "", "created_at": "2026-12-01T00:00:00Z"}]);
    let archive = zip(&[("backup.json", old.to_string().as_bytes())]);
    app.import(IMPORT, archive).await.ok();
    let purchases = app.get("/api/purchases").await.ok();
    assert_eq!(purchases.as_array().unwrap().len(), 1);
    assert_eq!(purchases[0]["id"], 3);
    assert_eq!(purchases[0]["category"], Value::Null);
    assert_eq!(purchases[0]["default_category"], "Suspension");
    assert_eq!(purchases[0]["optional"], false);
    assert_eq!(purchases[0]["choice"], Value::Null);
}
