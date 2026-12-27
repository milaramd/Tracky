mod common;

use axum::{
    body::Body,
    http::{Request, StatusCode, header},
};
use common::{Reply, TestApp};
use serde_json::json;

async fn get_as(app: &TestApp, uri: &str, cookie: &str) -> Reply {
    let request = Request::get(uri).header(header::COOKIE, cookie);
    app.send(request.body(Body::empty()).unwrap()).await
}

#[tokio::test]
async fn without_password_everything_is_open() {
    let app = TestApp::new();
    app.get("/api/state").await.ok();
    assert_eq!(app.get("/login").await.header("location"), "/");
    app.post("/api/login", json!({"password": "x"})).await.ok();
}

#[tokio::test]
async fn password_guards_everything_but_the_login() {
    let mut app = TestApp::with_password(Some("open sesame"));
    for uri in ["/", "/api/state", "/photos/0011223344556677.jpg", "/nope"] {
        app.get(uri).await.fails(StatusCode::UNAUTHORIZED);
    }
    let request = Request::get("/").header(header::ACCEPT, "text/html,*/*");
    let reply = app.send(request.body(Body::empty()).unwrap()).await;
    assert_eq!(reply.status, StatusCode::SEE_OTHER);
    assert_eq!(reply.header("location"), "/login");

    for uri in ["/healthz", "/login", "/login.js"] {
        assert_eq!(app.get(uri).await.status, StatusCode::OK, "{uri}");
    }

    app.post("/api/login", json!({"password": "wrong"}))
        .await
        .fails(StatusCode::UNAUTHORIZED);
    let reply = app
        .post("/api/login", json!({"password": "open sesame"}))
        .await;
    assert_eq!(reply.status, StatusCode::OK);
    let cookie = reply.header("set-cookie").to_owned();
    for attribute in ["HttpOnly", "SameSite=Lax", "Max-Age=7776000", "Path=/"] {
        assert!(cookie.contains(attribute), "{cookie}");
    }
    assert!(!cookie.contains("Secure"));

    let session = cookie.split(';').next().unwrap();
    get_as(&app, "/api/state", session).await.ok();
    get_as(&app, "/api/state", "e46_session=guess")
        .await
        .fails(StatusCode::UNAUTHORIZED);

    app.restart(Some("open sesame"));
    get_as(&app, "/api/state", session).await.ok();
    app.restart(Some("new password"));
    get_as(&app, "/api/state", session)
        .await
        .fails(StatusCode::UNAUTHORIZED);
}

#[tokio::test]
async fn repeated_guesses_are_throttled() {
    let app = TestApp::with_password(Some("right"));
    let login = |password: &'static str, client: &'static str| {
        Request::post("/api/login")
            .header(header::CONTENT_TYPE, "application/json")
            .header("x-forwarded-for", client)
            .body(json!({"password": password}).to_string().into())
            .unwrap()
    };
    for _ in 0..5 {
        app.send(login("wrong", "203.0.113.1"))
            .await
            .fails(StatusCode::UNAUTHORIZED);
    }
    app.send(login("right", "203.0.113.1"))
        .await
        .fails(StatusCode::TOO_MANY_REQUESTS);
    app.send(login("right", "203.0.113.2")).await.ok();
}

#[tokio::test]
async fn foreign_origins_cannot_write() {
    let app = TestApp::new();
    let request = |origin: &str| {
        Request::patch("/api/car")
            .header(header::HOST, "car.example")
            .header(header::ORIGIN, origin)
            .header(header::CONTENT_TYPE, "application/json")
            .body(Body::from(r#"{"km": 291000}"#))
            .unwrap()
    };
    for origin in ["https://evil.example", "null", "https://car.example:8443"] {
        app.send(request(origin)).await.fails(StatusCode::FORBIDDEN);
    }
    assert_eq!(app.state().await["car"]["km"], 290_000);
    app.send(request("https://car.example")).await.ok();
}

#[tokio::test]
async fn security_headers_are_everywhere() {
    let app = TestApp::with_password(Some("x"));
    for uri in ["/login", "/api/state", "/nope"] {
        let reply = app.get(uri).await;
        assert!(
            reply
                .header("content-security-policy")
                .contains("script-src 'self';")
        );
        assert_eq!(reply.header("x-content-type-options"), "nosniff");
    }
    assert_eq!(
        app.get("/api/state").await.header("cache-control"),
        "no-store"
    );
}
