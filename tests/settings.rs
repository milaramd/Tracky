mod common;

use axum::http::StatusCode;
use common::TestApp;
use serde_json::{Value, json};

#[tokio::test]
async fn look_and_tuning_survive_a_restart() {
    let mut app = TestApp::new();
    assert_eq!(app.state().await["look"], Value::Null);
    let look =
        json!({"place": "river-blue", "glass": true, "clear": 95, "mode": "dark", "marks": false});
    app.put("/api/settings/look", look.clone()).await.ok();
    // From before there were themes: read back as it was saved.
    assert_eq!(app.state().await["look"], look);
    let look = json!({"place": "river-blue", "theme": "liquid", "clear": 100, "clear_buttons": 40, "blur": 0, "blur_buttons": 40, "accent": "#BF5AF2", "mode": "dark", "marks": false});
    app.put("/api/settings/look", look.clone()).await.ok();
    for (key, value) in [
        ("place", json!("../x")),
        ("place", json!("")),
        ("clear", json!(101)),
        ("clear_buttons", json!(101)),
        ("blur", json!(41)),
        ("blur_buttons", json!(41)),
        ("accent", json!("red")),
        ("accent", json!("#12345")),
        ("accent", json!("#12345é")),
        ("mode", json!("neon")),
        ("theme", json!("neon")),
    ] {
        let mut bad = look.clone();
        bad[key] = value;
        app.put("/api/settings/look", bad)
            .await
            .fails(StatusCode::BAD_REQUEST);
    }
    let tune = json!({"now": {"front": 35, "parts": {}}, "saved": [{"name": "Street", "set": {}}]});
    app.put("/api/settings/tune", tune.clone()).await.ok();
    for bad in [json!([1]), json!({"other": 1})] {
        app.put("/api/settings/tune", bad)
            .await
            .fails(StatusCode::BAD_REQUEST);
    }
    app.restart(None);
    let state = app.state().await;
    assert_eq!(state["look"], look);
    assert_eq!(state["tune"], tune);
}

#[tokio::test]
async fn preferences_have_defaults_and_survive_a_restart() {
    let mut app = TestApp::new();
    let fresh = app.state().await["prefs"].clone();
    assert_eq!(fresh["tab"], "work");
    assert_eq!(fresh["distance"], "km");
    let mut mine = fresh.clone();
    for (key, value) in [("tab", json!("shopping")), ("distance", json!("mi"))] {
        mine[key] = value;
    }
    app.put("/api/settings/prefs", mine.clone()).await.ok();
    for (key, value) in [
        ("tab", json!("look")),
        ("layer", json!("boot")),
        ("speed", json!(39)),
        ("speed", json!(201)),
        ("text", json!(2)),
    ] {
        app.put("/api/settings/prefs", json!({ key: value }))
            .await
            .fails(StatusCode::BAD_REQUEST);
    }
    app.restart(None);
    assert_eq!(app.state().await["prefs"], mine);
    // What an older version did not know yet gets its default, and nothing at all resets.
    app.put("/api/settings/prefs", json!({"tab": "car"}))
        .await
        .ok();
    let mut partial = fresh.clone();
    partial["tab"] = "car".into();
    assert_eq!(app.state().await["prefs"], partial);
    app.put("/api/settings/prefs", json!({})).await.ok();
    assert_eq!(app.state().await["prefs"], fresh);
}
