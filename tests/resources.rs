mod common;

use axum::{
    body::Body,
    http::{Request, StatusCode, header},
};
use common::{PART, TestApp};
use serde_json::{Value, json};

#[tokio::test]
async fn catalogue_is_revalidated_and_compressed() {
    let app = TestApp::new();
    let reply = app.get("/api/catalog").await;
    let etag = reply.header("etag").to_owned();
    assert!(reply.ok()["categories"].is_array());

    let request = Request::get("/api/catalog").header(header::IF_NONE_MATCH, etag);
    let reply = app.send(request.body(Body::empty()).unwrap()).await;
    assert_eq!(reply.status, StatusCode::NOT_MODIFIED);
    assert!(reply.body.is_empty());

    let request = Request::get("/api/catalog").header(header::ACCEPT_ENCODING, "gzip");
    let reply = app.send(request.body(Body::empty()).unwrap()).await;
    assert_eq!(reply.header("content-encoding"), "gzip");
}

#[tokio::test]
async fn seed_applies_once() {
    let mut app = TestApp::new();
    let state = app.state().await;
    assert_eq!(state["car"]["km"], 290000);
    assert_eq!(state["parts"]["31-arm/2"]["status"], "todo");
    assert_eq!(state["counts"]["todo"], 1);
    assert_eq!(state["counts"]["none"], 1);

    app.put("/api/parts/31-arm/2", json!({"status": "ok"}))
        .await
        .ok();
    app.restart(None);
    assert_eq!(app.state().await["parts"]["31-arm/2"]["status"], "ok");
}

#[tokio::test]
async fn part_state_is_updated_partially() {
    let app = TestApp::new();
    let uri = "/api/parts/31-arm/1";
    app.put(
        uri,
        json!({"status": "watch", "priority": 3, "note": " play in the joint "}),
    )
    .await
    .ok();
    let state = app
        .put(
            uri,
            json!({"chosen_brand": "Meyle", "shop_url": "javascript:", "price_cents": -5}),
        )
        .await
        .ok();
    assert_eq!(state["status"], "watch");
    assert_eq!(state["priority"], 3);
    assert_eq!(state["note"], "play in the joint");
    assert_eq!(state["chosen_brand"], "Meyle");
    assert_eq!(state.get("shop_url"), None, "prices are purchases now");
    assert_eq!(state.get("price_cents"), None);

    let state = app
        .put(uri, json!({"chosen_brand": null, "note": null}))
        .await
        .ok();
    assert_eq!(state["chosen_brand"], Value::Null);
    assert_eq!(state["note"], "");
    assert_eq!(app.state().await["parts"][PART], state);

    // Encoded slashes reach the same part.
    let state = app
        .put("/api/parts/31-arm%2F1", json!({"status": "replaced"}))
        .await
        .ok();
    assert_eq!(state["priority"], 3);
    assert_eq!(app.get("/api/events").await.ok(), json!([]));
}

#[tokio::test]
async fn invalid_input_is_refused() {
    let app = TestApp::new();
    for body in [
        json!({"status": "broken"}),
        json!({"priority": 4}),
        json!({"priority": -1}),
        json!({"note": "x".repeat(4001)}),
    ] {
        app.put("/api/parts/31-arm/1", body)
            .await
            .fails(StatusCode::BAD_REQUEST);
    }
    app.put("/api/parts/31-arm/99", json!({"status": "ok"}))
        .await
        .fails(StatusCode::NOT_FOUND);
    app.patch("/api/car", json!({"km": "many"}))
        .await
        .fails(StatusCode::BAD_REQUEST);
    app.patch("/api/car", json!({"x": "y".repeat(20_000)}))
        .await
        .fails(StatusCode::BAD_REQUEST);

    let request = Request::patch("/api/car").header(header::CONTENT_TYPE, "application/json");
    app.send(request.body("[1".into()).unwrap())
        .await
        .fails(StatusCode::BAD_REQUEST);
    app.get("/api/nothing").await.fails(StatusCode::NOT_FOUND);
    app.delete("/api/state")
        .await
        .fails(StatusCode::METHOD_NOT_ALLOWED);
}

#[tokio::test]
async fn car_is_merged() {
    let app = TestApp::new();
    let car = app
        .patch("/api/car", json!({"plate": "1234 ABC", "name": null}))
        .await
        .ok();
    assert_eq!(car, json!({"km": 290000, "plate": "1234 ABC"}));
}

#[tokio::test]
async fn events_move_status_and_odometer() {
    let app = TestApp::new();
    let event = |kind: &str, date: &str, km: i64| json!({"part_id": PART, "kind": kind, "date": date, "km": km});

    app.post("/api/events", event("ordered", "2026-01-10", 290_100))
        .await
        .ok();
    let state = app.state().await;
    assert_eq!(state["parts"][PART]["status"], "ordered");
    assert_eq!(state["car"]["km"], 290_100);

    let replaced = app
        .post("/api/events", event("replaced", "2026-01-20", 290_500))
        .await
        .ok();
    app.post("/api/events", event("inspected", "2025-06-01", 280_000))
        .await
        .ok();
    let state = app.state().await;
    assert_eq!(state["parts"][PART]["status"], "replaced");
    assert_eq!(
        state["car"]["km"], 290_500,
        "an older reading must not lower it"
    );

    let events = app.get("/api/events?part_id=31-arm/1").await.ok();
    let dates: Vec<_> = events
        .as_array()
        .unwrap()
        .iter()
        .map(|e| &e["date"])
        .collect();
    assert_eq!(dates, ["2026-01-20", "2026-01-10", "2025-06-01"]);
    assert_eq!(
        app.get("/api/events?part_id=31-arm/2").await.ok(),
        json!([])
    );

    let uri = format!("/api/events/{}", replaced["id"]);
    let edited = app
        .patch(&uri, json!({"ref": "31126758513", "cost_cents": 9900}))
        .await
        .ok();
    assert_eq!(edited["ref"], "31126758513");
    assert_eq!(edited["date"], "2026-01-20");
    assert_eq!(app.delete(&uri).await.status, StatusCode::NO_CONTENT);
    app.delete(&uri).await.fails(StatusCode::NOT_FOUND);
}

#[tokio::test]
async fn a_refused_event_changes_nothing() {
    let app = TestApp::new();
    let before = app.state().await;
    for (body, status) in [
        (
            json!({"part_id": "31-arm/99", "kind": "replaced", "date": "2026-01-20", "km": 300_000}),
            StatusCode::NOT_FOUND,
        ),
        (
            json!({"part_id": PART, "kind": "replaced", "date": "2026-02-30", "km": 300_000}),
            StatusCode::BAD_REQUEST,
        ),
        (
            json!({"part_id": PART, "kind": "replaced", "date": "2026-01-20", "km": -1}),
            StatusCode::BAD_REQUEST,
        ),
        (
            json!({"part_id": PART, "kind": "sold", "date": "2026-01-20"}),
            StatusCode::BAD_REQUEST,
        ),
    ] {
        app.post("/api/events", body).await.fails(status);
    }
    assert_eq!(app.state().await, before);
    assert_eq!(app.get("/api/events").await.ok(), json!([]));
}

#[tokio::test]
async fn a_failure_halfway_rolls_the_event_back() {
    let app = TestApp::new();
    let db = rusqlite::Connection::open(app.dir.path().join("e46.db")).unwrap();
    db.execute_batch(
        "CREATE TRIGGER fail BEFORE UPDATE ON car BEGIN SELECT RAISE(ABORT, 'no'); END",
    )
    .unwrap();
    let body = json!({"part_id": PART, "kind": "replaced", "date": "2026-01-20", "km": 300_000});
    app.post("/api/events", body)
        .await
        .fails(StatusCode::INTERNAL_SERVER_ERROR);
    assert_eq!(app.get("/api/events").await.ok(), json!([]));
    assert_eq!(app.state().await["parts"][PART], Value::Null);
}

#[tokio::test]
async fn custom_part_takes_its_data_along() {
    let app = TestApp::new();
    let part = app
        .post(
            "/api/custom-parts",
            json!({"zone": "radio", "name": "Bluetooth module", "qty": 1}),
        )
        .await
        .ok();
    let id = part["id"].as_str().unwrap();
    assert!(id.starts_with("custom/"));

    let uri = format!("/api/custom-parts/{id}");
    let part = app.patch(&uri, json!({"oem": "84110000000"})).await.ok();
    assert_eq!(part["name"], "Bluetooth module");

    app.post(
        "/api/events",
        json!({"part_id": id, "kind": "ordered", "date": "2026-01-10"}),
    )
    .await
    .ok();
    app.upload(
        &[("target_type", "part"), ("target_id", id)],
        &[&common::jpeg(40, 30)],
    )
    .await
    .ok();
    assert_eq!(app.stored_files().len(), 2);

    assert_eq!(app.delete(&uri).await.status, StatusCode::NO_CONTENT);
    let state = app.state().await;
    assert_eq!(state["custom_parts"], json!([]));
    assert_eq!(state["photos"], json!([]));
    assert_eq!(state["parts"][id], Value::Null);
    assert_eq!(app.get("/api/events").await.ok(), json!([]));
    assert!(app.stored_files().is_empty());
}

#[tokio::test]
async fn pins() {
    let app = TestApp::new();
    let pin = json!({
        "zone": "door-fl", "kind": "scratch", "severity": 2,
        "pos": [0.8, 0.5, 1.25], "normal": [1, 0, 0], "found_on": "",
    });
    let created = app.post("/api/pins", pin.clone()).await.ok();
    assert_eq!(created["status"], "open");
    assert_eq!(created["pos"], json!([0.8, 0.5, 1.25]));
    assert_eq!(created["found_on"], Value::Null);

    let uri = format!("/api/pins/{}", created["id"]);
    let fixed = app
        .patch(&uri, json!({"status": "fixed", "size_mm": 35.5}))
        .await
        .ok();
    assert_eq!(fixed["status"], "fixed");
    assert_eq!(fixed["kind"], "scratch");
    assert_eq!(app.state().await["counts"]["pins_open"], 0);

    for (key, value) in [
        ("severity", json!(4)),
        ("pos", json!([1, 2])),
        ("pos", json!([1e9, 0, 0])),
        ("pos", Value::Null),
        ("kind", json!("hole")),
        ("size_mm", json!(-1)),
    ] {
        let mut bad = pin.clone();
        bad[key] = value;
        app.post("/api/pins", bad)
            .await
            .fails(StatusCode::BAD_REQUEST);
    }
    assert_eq!(app.delete(&uri).await.status, StatusCode::NO_CONTENT);
    assert_eq!(app.state().await["pins"], json!([]));
}
