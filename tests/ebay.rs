mod common;

use std::sync::{
    Arc,
    atomic::{AtomicUsize, Ordering},
};

use axum::{
    Form, Json, Router,
    extract::{Query, State},
    http::{HeaderMap, StatusCode},
    response::{IntoResponse, Response},
    routing::{get, post},
};
use common::{Reply, TestApp};
use e46::config::EbayConfig;
use serde_json::{Value, json};

const SETTINGS: &str = "/api/settings/ebay";
/// `me:hush`
const BASIC: &str = "Basic bWU6aHVzaA==";

#[derive(Default)]
struct Calls {
    tokens: AtomicUsize,
    searches: AtomicUsize,
}

/// Pretends to be api.ebay.com; the search text picks the answer.
async fn fake_ebay() -> (EbayConfig, Arc<Calls>) {
    let calls = Arc::new(Calls::default());
    let router = Router::new()
        .route("/identity/v1/oauth2/token", post(token))
        .route("/buy/browse/v1/item_summary/search", get(search))
        .with_state(calls.clone());
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
    let url = format!("http://{}", listener.local_addr().unwrap());
    tokio::spawn(async move { axum::serve(listener, router).await });
    (EbayConfig { url, keys: None }, calls)
}

async fn token(
    State(calls): State<Arc<Calls>>,
    headers: HeaderMap,
    Form(form): Form<Value>,
) -> Response {
    assert_eq!(form["grant_type"], "client_credentials");
    assert_eq!(form["scope"], "https://api.ebay.com/oauth/api_scope");
    if headers["authorization"] != BASIC {
        let error = json!({"error": "invalid_client"});
        return (StatusCode::UNAUTHORIZED, Json(error)).into_response();
    }
    let number = calls.tokens.fetch_add(1, Ordering::SeqCst) + 1;
    Json(json!({
        "access_token": format!("token-{number}"),
        "expires_in": 7200,
        "token_type": "Application Access Token",
    }))
    .into_response()
}

async fn search(
    State(calls): State<Arc<Calls>>,
    headers: HeaderMap,
    Query(query): Query<Value>,
) -> Response {
    calls.searches.fetch_add(1, Ordering::SeqCst);
    assert_eq!(headers["x-ebay-c-marketplace-id"], "EBAY_ES");
    assert_eq!(
        query["filter"],
        "buyingOptions:{FIXED_PRICE},conditions:{NEW},deliveryCountry:ES,priceCurrency:EUR"
    );
    let item = |title: &str, price: Value, shipping: Value| {
        json!({
            "title": title,
            "price": price,
            "shippingOptions": shipping,
            "seller": {"username": "shop", "feedbackPercentage": "99.0"},
            "itemWebUrl": format!("https://www.ebay.es/itm/{title}"),
        })
    };
    let eur = |value: &str| json!({"value": value, "currency": "EUR"});
    let shipping = |value: &str| json!([{"shippingCostType": "FIXED", "shippingCost": eur(value)}]);
    match query["q"].as_str().unwrap() {
        "31 12 & filter=x" => {
            let mut plain_link = item("plain", eur("1.00"), json!([]));
            plain_link["itemWebUrl"] = json!("http://www.ebay.es/itm/1");
            let mut script = item("script", eur("1.00"), json!([]));
            script["itemWebUrl"] = json!("javascript:alert(1)");
            let mut anonymous = item("unknown", eur("30.5"), Value::Null);
            anonymous.as_object_mut().unwrap().remove("seller");
            anonymous.as_object_mut().unwrap().remove("shippingOptions");
            let dollars = json!({"value": "1.00", "currency": "USD"});
            Json(json!({"total": 9, "itemSummaries": [
                item("dear", eur("20.00"), shipping("15.00")),
                item("cheap", eur("25.00"), shipping("0.0")),
                anonymous,
                item("dollars", dollars, json!([])),
                item("odd", eur("a lot"), json!([])),
                plain_link,
                script,
                {"title": "incomplete"},
                7,
            ]}))
            .into_response()
        }
        "many" => {
            let items: Vec<_> = (0..50)
                .map(|n| item(&n.to_string(), eur(&format!("{}.00", 50 - n)), json!([])))
                .collect();
            Json(json!({ "itemSummaries": items })).into_response()
        }
        "nothing" => Json(json!({"total": 0})).into_response(),
        "malformed" => "{\"itemSummaries\": [".into_response(),
        "busy" => StatusCode::TOO_MANY_REQUESTS.into_response(),
        "broken" => StatusCode::INTERNAL_SERVER_ERROR.into_response(),
        "forbidden" => StatusCode::FORBIDDEN.into_response(),
        "elsewhere" => (StatusCode::FOUND, [("location", "https://evil.example")]).into_response(),
        "revoked" if headers["authorization"] == "Bearer token-1" => {
            StatusCode::UNAUTHORIZED.into_response()
        }
        "revoked" => Json(json!({})).into_response(),
        "refused" => StatusCode::UNAUTHORIZED.into_response(),
        other => panic!("unexpected search {other:?}"),
    }
}

async fn set_keys(app: &TestApp, id: &str, secret: &str) -> Reply {
    app.put(SETTINGS, json!({"client_id": id, "client_secret": secret}))
        .await
}

async fn configured() -> (TestApp, Arc<Calls>) {
    let (ebay, calls) = fake_ebay().await;
    let mut app = TestApp::new();
    app.restart_with_ebay(ebay);
    set_keys(&app, "me", " hush ").await.ok();
    (app, calls)
}

#[tokio::test]
async fn offers_come_cheapest_first() {
    let (app, calls) = configured().await;
    let found = app
        .get("/api/prices?q=31%2012%20%26%20filter%3Dx")
        .await
        .ok();
    assert_eq!(
        found,
        json!({"configured": true, "offers": [
            {"title": "cheap", "price_cents": 2500, "shipping_cents": 0,
             "seller": "shop", "url": "https://www.ebay.es/itm/cheap"},
            {"title": "unknown", "price_cents": 3050, "shipping_cents": null,
             "seller": null, "url": "https://www.ebay.es/itm/unknown"},
            {"title": "dear", "price_cents": 2000, "shipping_cents": 1500,
             "seller": "shop", "url": "https://www.ebay.es/itm/dear"},
        ]})
    );
    let many = app.get("/api/prices?q=many").await.ok();
    assert_eq!(many["offers"].as_array().unwrap().len(), 20);
    assert_eq!(many["offers"][0]["price_cents"], 100);
    let nothing = app.get("/api/prices?q=nothing").await.ok();
    assert_eq!(nothing, json!({"configured": true, "offers": []}));
    assert_eq!(calls.tokens.load(Ordering::SeqCst), 1, "the token is kept");
}

#[tokio::test]
async fn upstream_trouble_is_explained() {
    let (app, calls) = configured().await;
    for (query, reason) in [
        ("malformed", "cannot be read"),
        ("busy", "try again later"),
        ("broken", "500"),
        ("forbidden", "Browse API"),
        ("elsewhere", "302"),
        ("refused", "refuses the keys"),
    ] {
        let message = app
            .get(&format!("/api/prices?q={query}"))
            .await
            .fails(StatusCode::BAD_GATEWAY);
        assert!(message.contains(reason), "{query}: {message}");
    }
    for uri in ["/api/prices", "/api/prices?q=%20"] {
        app.get(uri).await.fails(StatusCode::BAD_REQUEST);
    }
    app.get(&format!("/api/prices?q={}", "x".repeat(101)))
        .await
        .fails(StatusCode::BAD_REQUEST);
    assert_eq!(calls.searches.load(Ordering::SeqCst), 7, "refused: twice");

    let mut app = app;
    app.restart_with_ebay(EbayConfig {
        // Nothing listens on the discard port.
        url: "http://127.0.0.1:9".into(),
        keys: None,
    });
    let message = app
        .get("/api/prices?q=many")
        .await
        .fails(StatusCode::BAD_GATEWAY);
    assert!(message.contains("cannot be reached"), "{message}");
    set_keys(&app, "me", "hush")
        .await
        .fails(StatusCode::BAD_GATEWAY);
}

#[tokio::test]
async fn a_revoked_token_is_renewed() {
    let (app, calls) = configured().await;
    app.get("/api/prices?q=revoked").await.ok();
    assert_eq!(calls.tokens.load(Ordering::SeqCst), 2);
}

#[tokio::test]
async fn keys_are_checked_and_removable() {
    let (ebay, calls) = fake_ebay().await;
    let mut app = TestApp::new();
    app.restart_with_ebay(ebay);
    let off = json!({"configured": false});
    assert_eq!(app.get(SETTINGS).await.ok(), off);
    assert_eq!(
        app.get("/api/prices?q=many").await.ok(),
        json!({"configured": false, "offers": []})
    );

    let refused = set_keys(&app, "me", "wrong")
        .await
        .fails(StatusCode::BAD_REQUEST);
    assert!(refused.contains("eBay"), "{refused}");
    set_keys(&app, "me", "")
        .await
        .fails(StatusCode::BAD_REQUEST);
    set_keys(&app, "me", "hu\nsh")
        .await
        .fails(StatusCode::BAD_REQUEST);
    let message = app
        .put(SETTINGS, json!({"client_id": "me", "client_secret": 12345}))
        .await
        .fails(StatusCode::BAD_REQUEST);
    assert!(!message.contains("12345"));
    assert_eq!(app.get(SETTINGS).await.ok(), off);

    let on = json!({"configured": true});
    assert_eq!(set_keys(&app, "me", "hush").await.ok(), on);
    assert_eq!(app.get(SETTINGS).await.ok(), on);
    assert_eq!(calls.searches.load(Ordering::SeqCst), 0);
    assert_eq!(set_keys(&app, "", "").await.ok(), off);
    assert_eq!(app.get(SETTINGS).await.ok(), off);
}

#[tokio::test]
async fn keys_stay_out_of_backups_and_survive_a_restore() {
    let (app, _) = configured().await;
    let export = app.get("/api/export").await.body;
    let mut archive = zip::ZipArchive::new(std::io::Cursor::new(export.clone())).unwrap();
    let mut manifest = String::new();
    std::io::Read::read_to_string(&mut archive.by_name("backup.json").unwrap(), &mut manifest)
        .unwrap();
    assert!(!manifest.contains("hush") && !manifest.contains("client"));
    assert!(!app.state().await.to_string().contains("hush"));

    app.import("/api/import?confirm=replace", export).await.ok();
    assert_eq!(app.get(SETTINGS).await.ok(), json!({"configured": true}));
    app.get("/api/prices?q=many").await.ok();
}

#[tokio::test]
async fn keys_from_the_environment_win() {
    let (ebay, _) = fake_ebay().await;
    let mut app = TestApp::new();
    app.restart_with_ebay(EbayConfig {
        keys: Some(("me".into(), "hush".into())),
        ..ebay
    });
    assert_eq!(app.get(SETTINGS).await.ok(), json!({"configured": true}));
    app.get("/api/prices?q=many").await.ok();
    set_keys(&app, "a", "b")
        .await
        .fails(StatusCode::BAD_REQUEST);
}
