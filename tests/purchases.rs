mod common;

use std::fs;

use axum::http::{Method, Request, StatusCode, header};
use common::{PART, TestApp};
use serde_json::{Value, json};

const IMPORT: &str = "/api/purchases/import";
const DRY_RUN: &str = "/api/purchases/import?dry_run=1";

/// Struts share a number between both sides; the bolt is used in three places.
fn garage() -> TestApp {
    let dir = tempfile::tempdir().unwrap();
    let catalog = json!({"categories": [{"diagrams": [{"parts": [
        {"id": "31-strut/1", "name": "Strut", "side": "L", "oem": "31311091553"},
        {"id": "31-strut/2", "name": "Strut", "side": "R", "oem": "31311091553"},
        {"id": "31-arm/1", "name": "Arm", "side": "L", "oem": "31126758513",
         "old_refs": ["31126750000"], "alt": [{"brand": "Meyle", "ref": "316 050 0043/HD"}]},
        {"id": "a/1", "name": "Bolt", "oem": "07119904544"},
        {"id": "b/1", "name": "Bolt", "oem": "07119904544"},
        {"id": "c/1", "name": "Screw", "oem": null, "old_refs": ["07119904544"]},
    ]}]}]});
    fs::write(dir.path().join("catalog.json"), catalog.to_string()).unwrap();
    fs::write(dir.path().join("seed.json"), "{}").unwrap();
    TestApp::start(dir, None)
}

async fn send(app: &TestApp, uri: &str, csv: impl Into<Vec<u8>>) -> common::Reply {
    let request = Request::post(uri).header(header::CONTENT_TYPE, "text/csv");
    app.send(request.body(csv.into().into()).unwrap()).await
}

async fn import(app: &TestApp, csv: &str) -> Value {
    send(app, IMPORT, csv).await.ok()
}

async fn purchases(app: &TestApp) -> Vec<Value> {
    let list = app.get("/api/purchases").await.ok();
    list.as_array().unwrap().clone()
}

fn today() -> String {
    chrono::Local::now().date_naive().to_string()
}

#[track_caller]
fn actions(report: &Value) -> Vec<&str> {
    let rows = report["rows"].as_array().unwrap();
    rows.iter().map(|r| r["action"].as_str().unwrap()).collect()
}

#[tokio::test]
async fn crud() {
    let app = TestApp::new();
    let oil = app
        .post("/api/purchases", json!({"name": " Oil ", "kind": "fluid"}))
        .await;
    assert_eq!(oil.status, StatusCode::CREATED);
    let oil = oil.ok();
    assert_eq!(oil["name"], "Oil");
    assert_eq!(oil["qty"], 1);
    assert_eq!(oil["status"], "to_buy");
    for key in [
        "part_id",
        "brand",
        "ref",
        "shop",
        "url",
        "unit_cents",
        "bought_on",
    ] {
        assert_eq!(oil.get(key), Some(&Value::Null), "{key}");
    }
    let arm = app
        .post(
            "/api/purchases",
            json!({"part_id": PART, "url": "https://shop.example/1", "qty": 2, "unit_cents": 8990}),
        )
        .await
        .ok();
    assert_eq!(purchases(&app).await, [arm.clone(), oil.clone()]);
    assert_eq!(app.state().await["purchases"], json!([arm, oil]));

    let uri = format!("/api/purchases/{}", oil["id"]);
    let edited = app
        .patch(&uri, json!({"unit_cents": 3000, "id": 99}))
        .await
        .ok();
    assert_eq!(edited["id"], oil["id"]);
    assert_eq!(edited["unit_cents"], 3000);
    assert_eq!(edited["kind"], "fluid");
    assert_eq!(edited["created_at"], oil["created_at"]);

    assert_eq!(app.delete(&uri).await.status, StatusCode::NO_CONTENT);
    app.delete(&uri).await.fails(StatusCode::NOT_FOUND);
    app.patch(&uri, json!({}))
        .await
        .fails(StatusCode::NOT_FOUND);
    assert_eq!(purchases(&app).await.len(), 1);
}

#[tokio::test]
async fn invalid_purchases_are_refused() {
    let app = TestApp::new();
    for body in [
        json!({}),
        json!({"name": "  ", "part_id": ""}),
        json!({"name": "Oil", "url": "javascript:alert(1)"}),
        json!({"name": "Oil", "url": "shop.example"}),
        json!({"name": "Oil", "qty": 0}),
        json!({"name": "Oil", "qty": 1000}),
        json!({"name": "Oil", "qty": 1.5}),
        json!({"name": "Oil", "unit_cents": -1}),
        json!({"name": "Oil", "unit_cents": 1_000_000_001}),
        json!({"name": "Oil", "kind": "food"}),
        json!({"name": "Oil", "status": "fitted"}),
        json!({"name": "Oil", "status": "bought", "bought_on": "2026-02-30"}),
        json!({"name": "x".repeat(201)}),
    ] {
        app.post("/api/purchases", body.clone())
            .await
            .fails(StatusCode::BAD_REQUEST);
    }
    app.post("/api/purchases", json!({"part_id": "31-arm/99"}))
        .await
        .fails(StatusCode::NOT_FOUND);
    assert!(purchases(&app).await.is_empty());

    let arm = app
        .post("/api/purchases", json!({"part_id": PART}))
        .await
        .ok();
    let uri = format!("/api/purchases/{}", arm["id"]);
    app.patch(&uri, json!({"part_id": null}))
        .await
        .fails(StatusCode::BAD_REQUEST);
    app.patch(&uri, json!({"part_id": "custom/5"}))
        .await
        .fails(StatusCode::NOT_FOUND);
    assert_eq!(purchases(&app).await, [arm]);

    let request = Request::builder()
        .method(Method::POST)
        .uri(IMPORT)
        .header(header::HOST, "car.example")
        .header(header::ORIGIN, "https://evil.example");
    app.send(request.body("part\nOil".into()).unwrap())
        .await
        .fails(StatusCode::FORBIDDEN);
    let locked = TestApp::with_password(Some("open sesame"));
    send(&locked, IMPORT, "part\nOil")
        .await
        .fails(StatusCode::UNAUTHORIZED);
}

#[tokio::test]
async fn purchase_dates_are_not_guessed() {
    let app = TestApp::new();
    let create = |extra: Value| {
        let mut body = json!({"name": "Oil", "status": "bought"});
        body.as_object_mut()
            .unwrap()
            .extend(extra.as_object().unwrap().clone());
        app.post("/api/purchases", body)
    };
    assert_eq!(create(json!({})).await.ok()["bought_on"], today());
    let dated = create(json!({"bought_on": "2026-01-10"})).await.ok();
    assert_eq!(dated["bought_on"], "2026-01-10");
    let unknown = create(json!({"bought_on": null})).await.ok();
    assert_eq!(unknown["bought_on"], Value::Null);

    let uri = format!("/api/purchases/{}", unknown["id"]);
    for patch in [
        json!({"note": "from the glovebox"}),
        json!({"status": "bought"}),
        json!({"bought_on": null}),
    ] {
        let patched = app.patch(&uri, patch).await.ok();
        assert_eq!(patched["bought_on"], Value::Null);
    }

    let uri = format!("/api/purchases/{}", dated["id"]);
    let planned = app.patch(&uri, json!({"status": "to_buy"})).await.ok();
    assert_eq!(planned["bought_on"], Value::Null);
    let planned = app
        .patch(&uri, json!({"bought_on": "2026-01-10"}))
        .await
        .ok();
    assert_eq!(planned["bought_on"], Value::Null, "not bought yet");
    let bought = app.patch(&uri, json!({"status": "bought"})).await.ok();
    assert_eq!(bought["bought_on"], today());
    app.patch(&uri, json!({"status": "to_buy"})).await.ok();
    let bought = app
        .patch(&uri, json!({"status": "bought", "bought_on": null}))
        .await
        .ok();
    assert_eq!(bought["bought_on"], Value::Null);
}

#[tokio::test]
async fn the_part_follows_its_purchase() {
    let app = TestApp::new();
    for (before, status, after) in [
        ("none", "to_buy", "todo"),
        ("ok", "to_buy", "todo"),
        ("watch", "to_buy", "todo"),
        ("ordered", "to_buy", "ordered"),
        ("replaced", "to_buy", "replaced"),
        ("none", "bought", "ordered"),
        ("todo", "bought", "ordered"),
        ("replaced", "bought", "replaced"),
    ] {
        app.put("/api/parts/31-arm/1", json!({"status": before}))
            .await
            .ok();
        app.post("/api/purchases", json!({"part_id": PART, "status": status}))
            .await
            .ok();
        assert_eq!(app.part_status(PART).await, after, "{before} {status}");
    }

    // Only a change of status or part counts.
    app.put("/api/parts/31-arm/1", json!({"status": "ok"}))
        .await
        .ok();
    let uri = format!("/api/purchases/{}", purchases(&app).await[0]["id"]);
    app.patch(&uri, json!({"note": "x", "status": "bought"}))
        .await
        .ok();
    assert_eq!(app.part_status(PART).await, "ok");
    app.patch(&uri, json!({"part_id": "31-arm/2"})).await.ok();
    assert_eq!(app.part_status("31-arm/2").await, "ordered");
    app.delete(&uri).await;
    assert_eq!(app.part_status("31-arm/2").await, "ordered");
}

#[tokio::test]
async fn purchases_outlive_a_custom_part() {
    let app = TestApp::new();
    let part = app
        .post(
            "/api/custom-parts",
            json!({"zone": "radio", "name": "Module"}),
        )
        .await
        .ok();
    let id = part["id"].as_str().unwrap();
    for name in [Value::Null, json!("Bluetooth")] {
        app.post("/api/purchases", json!({"part_id": id, "name": name}))
            .await
            .ok();
    }
    app.delete(&format!("/api/custom-parts/{id}")).await;
    let left = purchases(&app).await;
    assert_eq!(left[0]["name"], "Bluetooth");
    assert_eq!(left[1]["name"], "Module");
    assert!(left.iter().all(|p| p["part_id"].is_null()));
}

fn version_1(rows: &str) -> TestApp {
    let dir = tempfile::tempdir().unwrap();
    let db = rusqlite::Connection::open(dir.path().join("e46.db")).unwrap();
    db.execute_batch(include_str!("common/v1.sql")).unwrap();
    db.execute_batch(rows).unwrap();
    TestApp::start(dir, None)
}

#[tokio::test]
async fn version_1_database_is_converted() {
    let mut app = version_1(
        "INSERT INTO part_states VALUES
            ('a/1', 'replaced', 2, 'keep me', 'X1', 1, 'Meyle', 'M1', 'https://a.example', 9999, '2026-03-01T00:00:00Z'),
            ('b/1', 'watch', 1, '', NULL, 0, 'Febi', 'F1', 'https://b.example', NULL, '2026-03-02T00:00:00Z'),
            ('c/1', 'ordered', 0, '', NULL, 0, NULL, NULL, NULL, 1200, '2026-03-03T00:00:00Z'),
            ('d/1', 'replaced', 0, '', NULL, 0, NULL, NULL, NULL, 700, '2026-03-04T00:00:00Z'),
            ('e/1', 'todo', 3, 'no price', NULL, 0, NULL, NULL, NULL, NULL, '2026-03-05T00:00:00Z');
         INSERT INTO events (part_id, kind, date, cost_cents, brand, ref, note, created_at) VALUES
            ('a/1', 'inspected', '2026-01-01', 3000, NULL, NULL, 'alignment', '2026-01-01T10:00:00Z'),
            ('a/1', 'replaced', '2026-01-20', 8800, 'Meyle', 'M1', '', '2026-01-20T10:00:00Z'),
            ('b/1', 'inspected', '2026-01-02', 0, NULL, NULL, '', '2026-01-02T10:00:00Z'),
            ('c/1', 'ordered', '2026-02-01', NULL, NULL, NULL, '', '2026-02-01T10:00:00Z'),
            ('d/1', 'replaced', '2026-02-02', NULL, NULL, NULL, '', '2026-02-02T10:00:00Z');",
    );
    let found: Vec<Value> = purchases(&app)
        .await
        .iter()
        .map(|p| {
            json!([
                p["part_id"],
                p["kind"],
                p["ref"],
                p["url"],
                p["unit_cents"],
                p["status"],
                p["bought_on"],
                p["note"]
            ])
        })
        .collect();
    let expected = json!([
        ["d/1", "part", null, null, 700, "bought", null, ""],
        ["c/1", "part", null, null, 1200, "bought", "2026-02-01", ""],
        [
            "b/1",
            "part",
            "F1",
            "https://b.example",
            null,
            "to_buy",
            null,
            ""
        ],
        [
            "a/1",
            "part",
            "M1",
            "https://a.example",
            8800,
            "bought",
            "2026-01-20",
            ""
        ],
        [
            "a/1",
            "other",
            null,
            null,
            3000,
            "bought",
            "2026-01-01",
            "alignment"
        ],
    ]);
    assert_eq!(json!(found), expected);

    let state = app.state().await;
    assert_eq!(state["parts"]["a/1"]["note"], "keep me");
    assert_eq!(state["parts"]["a/1"]["oem_override"], "X1");
    assert_eq!(state["parts"]["b/1"]["status"], "watch");
    assert_eq!(state["parts"]["e/1"]["priority"], 3);
    assert_eq!(state["parts"].as_object().unwrap().len(), 5);
    let events = app.get("/api/events?part_id=a/1").await.ok();
    assert_eq!(events[0]["cost_cents"], 8800, "history stays readable");

    app.restart(None);
    assert_eq!(app.state().await, state, "converted once");

    // A backup taken before the update converts to the same purchases.
    let before = json!({
        "format": "e46-backup", "version": 1, "car": {}, "custom_parts": [], "pins": [],
        "photos": [], "events": app.get("/api/events").await.ok(),
        "parts": {
            "a/1": {"status": "replaced", "chosen_brand": "Meyle", "chosen_ref": "M1", "shop_url": "https://a.example",
                    "price_cents": 9999, "updated_at": "2026-03-01T00:00:00Z"},
            "b/1": {"status": "watch", "chosen_brand": "Febi", "chosen_ref": "F1", "shop_url": "https://b.example",
                    "price_cents": null, "updated_at": "2026-03-02T00:00:00Z"},
            "c/1": {"status": "ordered", "price_cents": 1200, "updated_at": "2026-03-03T00:00:00Z"},
            "d/1": {"status": "replaced", "price_cents": 700, "updated_at": "2026-03-04T00:00:00Z"},
            "e/1": {"status": "todo", "shop_url": null, "updated_at": "2026-03-05T00:00:00Z"},
        },
    });
    let mut zip = zip::ZipWriter::new(std::io::Cursor::new(Vec::new()));
    zip.start_file("backup.json", zip::write::SimpleFileOptions::default())
        .unwrap();
    std::io::Write::write_all(&mut zip, before.to_string().as_bytes()).unwrap();
    let converted = purchases(&app).await;
    app.import(
        "/api/import?confirm=replace",
        zip.finish().unwrap().into_inner(),
    )
    .await
    .ok();
    assert_eq!(purchases(&app).await, converted);
}

#[tokio::test]
async fn seed_prices_become_purchases() {
    let dir = tempfile::tempdir().unwrap();
    let seed = json!({"part_states": [
        {"part_id": "a/1", "status": "todo", "shop_url": "https://a.example", "price_cents": 100},
        {"part_id": "b/1", "status": "ordered", "price_cents": 200},
        {"part_id": "c/1", "status": "todo"},
    ]});
    fs::write(dir.path().join("seed.json"), seed.to_string()).unwrap();
    let app = TestApp::start(dir, None);
    let mut found = purchases(&app).await;
    found.sort_by_key(|p| p["part_id"].to_string());
    assert_eq!(found.len(), 2);
    assert_eq!(found[0]["status"], "to_buy");
    assert_eq!(found[0]["url"], "https://a.example");
    assert_eq!(found[1]["status"], "bought");
    assert_eq!(found[1]["bought_on"], Value::Null);
}

#[tokio::test]
async fn csv_dry_run_apply_and_import_again() {
    let app = garage();
    let csv = "Pieza;Nº;OEM;Lado;Marca;Referencia;Tienda;Enlace;Cantidad;Precio;Estado;Fecha;Prioridad;Nota\r\n\
        Amortiguador;1;31 31 1 091 553;derecha;Sachs;S1;Autodoc;https://autodoc.example/s1;1;1.089,50 €;pendiente;;urgente;\r\n\
        Brazo;2;31126758513;;Meyle;;;;2;45,00;comprado;05/12/2026;;\"con; tornillos\"\r\n\
        ;3;07119904544;;;;;;4;0,80;montado;06/12/26;;\r\n\
        \r\n\
        Aceite;4;;;;;;;1;;;;;\r\n\
        Filtro;5;;;;;;ftp://x;0;gratis;quizas;32/01/2026;9;\r\n";
    let before = app.state().await;
    let preview = send(&app, DRY_RUN, csv).await.ok();
    assert_eq!(preview["applied"], false);
    assert_eq!(app.state().await, before);
    assert_eq!(app.get("/api/events").await.ok(), json!([]));

    assert_eq!(preview["ignored_columns"], json!(["Nº"]));
    assert_eq!(preview["columns"][0], "part");
    assert_eq!(actions(&preview), ["new", "new", "new", "new", "skip"]);
    assert_eq!(
        preview["summary"],
        json!({"new": 4, "update": 0, "skip": 1, "to_buy_cents": 108_950,
               "bought_cents": 9320, "unpriced": 1})
    );
    let rows = &preview["rows"];
    assert_eq!(
        rows[0]["part"],
        json!({"id": "31-strut/2", "name": "Strut", "side": "R"})
    );
    assert_eq!(rows[0]["matched_by"], "number");
    assert_eq!(rows[0]["part_status"], "todo");
    assert_eq!(rows[0]["warnings"], json!([]));
    assert_eq!(rows[0]["purchase"]["name"], "Amortiguador");
    assert_eq!(rows[1]["purchase"]["note"], "con; tornillos");
    assert_eq!(rows[1]["purchase"]["bought_on"], "2026-12-05");
    assert_eq!(rows[1]["part_status"], "ordered");
    assert_eq!(rows[2]["part_status"], "replaced");
    assert_eq!(
        rows[2]["warnings"].as_array().unwrap().len(),
        1,
        "two bolts"
    );
    assert_eq!(rows[3]["line"], 6);
    assert_eq!(rows[3]["part"], Value::Null);
    assert_eq!(rows[3]["part_status"], Value::Null);
    assert_eq!(rows[4]["problems"].as_array().unwrap().len(), 6);
    assert_eq!(rows[4]["purchase"]["name"], "Filtro");
    assert_eq!(rows[4]["purchase"]["id"], Value::Null);

    let applied = import(&app, csv).await;
    assert_eq!(applied["applied"], true);
    assert_eq!(applied["summary"], preview["summary"]);
    let stored = purchases(&app).await;
    assert_eq!(stored.len(), 4);
    for row in &applied["rows"].as_array().unwrap()[..4] {
        assert!(stored.contains(&row["purchase"]));
    }
    let state = app.state().await;
    assert_eq!(state["parts"]["31-strut/2"]["priority"], 3);
    assert_eq!(state["parts"]["a/1"]["status"], "replaced");
    let events = app.get("/api/events").await.ok();
    assert_eq!(events.as_array().unwrap().len(), 1);
    assert_eq!(events[0]["date"], "2026-12-06");
    assert_eq!(events[0]["cost_cents"], Value::Null);

    let again = import(&app, csv).await;
    assert_eq!(
        actions(&again),
        ["update", "update", "update", "update", "skip"]
    );
    assert_eq!(purchases(&app).await, stored);
    assert_eq!(app.get("/api/events").await.ok(), events);
}

#[tokio::test]
async fn csv_updates_only_filled_cells() {
    let app = garage();
    import(
        &app,
        "part_id,ref,shop,price,note,date,status\n31-arm/1,R1,Shop,10.00,first,2026-01-05,bought",
    )
    .await;
    let report = import(
        &app,
        "part_id,ref,shop,price,note,qty\n31-arm/1,r1,SHOP,12.00,,3",
    )
    .await;
    assert_eq!(actions(&report), ["update"]);
    let stored = purchases(&app).await;
    assert_eq!(stored.len(), 1);
    assert_eq!(stored[0]["unit_cents"], 1200);
    assert_eq!(stored[0]["qty"], 3);
    assert_eq!(stored[0]["note"], "first");
    assert_eq!(stored[0]["status"], "bought");
    assert_eq!(stored[0]["bought_on"], "2026-01-05");

    // By id, everything can change, but a different subject is worth a warning.
    let id = &stored[0]["id"];
    let report = import(
        &app,
        &format!("id,part,shop\n{id},Arm bush,Other\n{id},x,y"),
    )
    .await;
    assert_eq!(actions(&report), ["update", "skip"]);
    let stored = purchases(&app).await;
    assert_eq!(stored[0]["name"], "Arm bush");
    assert_eq!(stored[0]["part_id"], "31-arm/1");
    let report = import(&app, &format!("id,part_id,part\n{id},a/1,Bolt set")).await;
    assert_eq!(
        report["rows"][0]["warnings"],
        json!(["replaces \"Arm bush\""])
    );

    // The same row twice is two purchases, now and the next time.
    let twice = "part,shop\nHose clamp,Shop\nHose clamp,Shop\n";
    assert_eq!(actions(&import(&app, twice).await), ["new", "new"]);
    assert_eq!(actions(&import(&app, twice).await), ["update", "update"]);
    assert_eq!(purchases(&app).await.len(), 3);
}

#[tokio::test]
async fn csv_dates_are_not_guessed() {
    let app = garage();
    let csv = "part_id,status\n31-arm/1,bought\na/1,fitted\n";
    let report = import(&app, csv).await;
    let rows = &report["rows"];
    assert_eq!(rows[0]["purchase"]["bought_on"], Value::Null);
    assert_eq!(rows[0]["warnings"], json!([]));
    assert_eq!(rows[1]["purchase"]["bought_on"], Value::Null);
    assert_eq!(rows[1]["part_status"], "replaced");
    assert_eq!(rows[1]["warnings"].as_array().unwrap().len(), 1);
    assert_eq!(app.get("/api/events").await.ok(), json!([]));

    // Bought on a known day says nothing about the day it was fitted.
    import(&app, "part_id,status,date\n31-arm/1,bought,2026-01-05").await;
    import(&app, "part_id,status\n31-arm/1,fitted").await;
    assert_eq!(app.part_status("31-arm/1").await, "replaced");
    assert_eq!(app.get("/api/events").await.ok(), json!([]));
    assert_eq!(purchases(&app).await[1]["bought_on"], "2026-01-05");

    let report = import(&app, "part,date\nOil,2026-01-05").await;
    assert_eq!(report["rows"][0]["purchase"]["bought_on"], Value::Null);
    assert_eq!(report["rows"][0]["warnings"].as_array().unwrap().len(), 1);
}

#[tokio::test]
async fn csv_part_matching() {
    let app = garage();
    let custom = app
        .post(
            "/api/custom-parts",
            json!({"zone": "radio", "name": "Module", "oem": "84-11"}),
        )
        .await
        .ok();
    app.put("/api/parts/31-strut/2", json!({"oem_override": "NEW1"}))
        .await
        .ok();
    app.put("/api/parts/b/1", json!({"status": "watch"}))
        .await
        .ok();
    let report = send(
        &app,
        DRY_RUN,
        "part,part_id,oem,side,ref\n\
         strut left,,31311091553,L,\n\
         strut any,,31311091553,,\n\
         arm by old number,,31-12-6-750-000,,\n\
         arm by aftermarket number,,,,3160500043HD\n\
         wrong side,,31126758513,right,\n\
         watched bolt,,07119904544,,\n\
         custom,,8411,,\n\
         override,,new1,,\n\
         id wins,a/1,31126758513,,\n\
         unknown id,z/9,31126758513,,\n\
         unknown number,,123,,\n",
    )
    .await
    .ok();
    let found: Vec<_> = report["rows"]
        .as_array()
        .unwrap()
        .iter()
        .map(|row| {
            let warnings = row["warnings"].as_array().unwrap().len();
            json!([row["part"]["id"], row["matched_by"], warnings])
        })
        .collect();
    let expected = json!([
        ["31-strut/1", "number", 0],
        ["31-strut/1", "number", 1],
        ["31-arm/1", "number", 0],
        ["31-arm/1", "number", 0],
        ["31-arm/1", "number", 1],
        ["b/1", "number", 0],
        [custom["id"], "number", 0],
        ["31-strut/2", "number", 0],
        ["a/1", "part_id", 0],
        ["31-arm/1", "number", 1],
        [null, null, 1],
    ]);
    assert_eq!(json!(found), expected);
    let unlinked = &report["rows"][10]["purchase"];
    assert_eq!(unlinked["ref"], "123", "the number is not lost");
}

/// The part that was preferred for its status has moved on by the second time.
#[tokio::test]
async fn an_ambiguous_row_finds_its_purchase_again() {
    let app = garage();
    app.put("/api/parts/b/1", json!({"status": "todo"}))
        .await
        .ok();
    let csv = "oem,status,date\n07119904544,fitted,2026-01-05\n";
    assert_eq!(import(&app, csv).await["rows"][0]["part"]["id"], "b/1");
    let again = import(&app, csv).await;
    assert_eq!(actions(&again), ["update"]);
    assert_eq!(again["rows"][0]["part"]["id"], "b/1");
    assert_eq!(app.part_status("a/1").await, Value::Null);
}

#[tokio::test]
async fn csv_round_trip() {
    let app = garage();
    for body in [
        json!({"part_id": "31-strut/2", "brand": "Sachs", "ref": "S,1", "shop": "Größe \"24\"",
               "url": "https://a.example/?a=1,2;3", "qty": 2, "unit_cents": 123_456,
               "status": "bought", "bought_on": "2026-01-05", "note": "two\nlines"}),
        json!({"part_id": "31-strut/1", "name": "Own name", "status": "bought", "bought_on": null}),
        json!({"name": "Envío", "kind": "shipping", "unit_cents": 5}),
        json!({"name": "Envío", "kind": "shipping", "unit_cents": 5}),
    ] {
        app.post("/api/purchases", body).await.ok();
    }
    app.put("/api/parts/31-strut/2", json!({"priority": 2}))
        .await
        .ok();
    let state = app.state().await;
    let export = app.get("/api/purchases.csv").await;
    assert_eq!(export.header("content-type"), "text/csv; charset=utf-8");
    assert_eq!(
        export.header("content-disposition"),
        "attachment; filename=\"e46-shopping.csv\""
    );
    let text = std::str::from_utf8(&export.body).unwrap();
    assert!(text.starts_with(
        "\u{feff}id,part,part_id,oem,side,kind,brand,ref,shop,link,qty,unit_price,status,date,priority,note\r\n"
    ));

    let report = import(&app, text).await;
    assert_eq!(actions(&report), ["update"; 4]);
    for row in report["rows"].as_array().unwrap() {
        assert_eq!(row["warnings"], json!([]));
    }
    assert_eq!(app.state().await, state);

    let other = garage();
    import(&other, text).await;
    let strip = |mut list: Vec<Value>| {
        for purchase in &mut list {
            let fields = purchase.as_object_mut().unwrap();
            fields.remove("id");
            fields.remove("created_at");
        }
        list.sort_by_key(Value::to_string);
        list
    };
    assert_eq!(strip(purchases(&other).await), strip(purchases(&app).await));
    assert_eq!(other.state().await["parts"]["31-strut/2"]["priority"], 2);
}

#[tokio::test]
async fn unusable_csv_changes_nothing() {
    let app = garage();
    let before = app.state().await;
    for csv in [
        String::new(),
        "Oil,12.50\n".into(),
        "part\nOil\n\"open".into(),
        format!("part\n{}", "Oil\n".repeat(2001)),
        "\0\0\0".into(),
    ] {
        send(&app, IMPORT, csv).await.fails(StatusCode::BAD_REQUEST);
    }
    let large = format!("part,note\nOil,{}\n", "x".repeat(1024 * 1024));
    let message = send(&app, IMPORT, large)
        .await
        .fails(StatusCode::PAYLOAD_TOO_LARGE);
    assert!(message.contains("1 MB"), "{message}");

    let report = import(
        &app,
        "part,price\nOil,1.234\nOil,12,50\nOil,-1\nOil,99999999999\n,5\n",
    )
    .await;
    assert_eq!(actions(&report), ["skip"; 5]);
    assert_eq!(app.state().await, before);

    // The largest file allowed.
    let report = import(&app, &format!("part\n{}", "Oil\n".repeat(2000))).await;
    assert_eq!(report["summary"]["new"], 2000);
}

#[tokio::test]
async fn a_failed_import_rolls_back() {
    let app = garage();
    let db = rusqlite::Connection::open(app.dir.path().join("e46.db")).unwrap();
    db.execute_batch(
        "CREATE TRIGGER fail BEFORE INSERT ON events BEGIN SELECT RAISE(ABORT, 'no'); END",
    )
    .unwrap();
    let before = app.state().await;
    send(
        &app,
        IMPORT,
        "part_id,status,date\n31-arm/1,bought,\na/1,fitted,2026-01-05\n",
    )
    .await
    .fails(StatusCode::INTERNAL_SERVER_ERROR);
    assert_eq!(app.state().await, before);
}
