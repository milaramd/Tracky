mod common;

use std::{
    collections::BTreeMap,
    fs,
    path::PathBuf,
    sync::{Arc, Mutex},
};

use axum::{
    Form, Json, Router,
    body::Body,
    http::{Method, Request, StatusCode, header},
    routing::post,
};
use base64::prelude::{BASE64_URL_SAFE_NO_PAD, Engine};
use common::{PART, Reply, TestApp, jpeg};
use e46::{
    accounts::{self, Google, Settings, cli},
    config::{Config, EbayConfig},
};
use http_body_util::BodyExt;
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use tempfile::TempDir;
use tower::ServiceExt;

const PASSWORD: &str = "Correct horse 1!";
const IMPORT: &str = "/api/import?confirm=replace";

struct Site {
    router: Router,
    code: Option<String>,
    dir: TempDir,
}

/// Of a form: name and content.
type Fields<'a> = &'a [(&'a str, &'a [u8])];
/// Session cookie of a logged-in person.
type Cookie = String;

fn settings() -> Settings {
    Settings {
        url: Some("https://car.example".into()),
        ..Settings::default()
    }
}

impl Site {
    fn new() -> Self {
        Self::with(settings())
    }

    fn with(settings: Settings) -> Self {
        let dir = tempfile::tempdir().unwrap();
        let catalog = json!({
            "car": {"name": "BMW E46", "body": "Sedan", "type_code": "AM11", "vin7": "XY12345", "built": "July 1999"},
            "categories": [{"mg": "31", "name": "Front axle", "diagrams": [
                {"id": "31-arm", "name": "Arms", "zone": "control-arm-front", "parts": [
                    {"id": "31-arm/1", "pos": "1", "name": "Arm, left"},
                    {"id": "31-arm/2", "pos": "2", "name": "Arm, right"},
                ]},
            ]}],
        });
        let seed = json!({"car": {"plate": "OWNER 1"}, "part_states": [{"part_id": PART, "status": "todo"}]});
        fs::write(dir.path().join("catalog.json"), catalog.to_string()).unwrap();
        fs::write(dir.path().join("seed.json"), seed.to_string()).unwrap();
        Self::start(dir, settings)
    }

    fn start(dir: TempDir, settings: Settings) -> Self {
        let config = Config {
            bind: "127.0.0.1:0".parse().unwrap(),
            data_dir: dir.path().to_owned(),
            password: None,
            secure_cookie: false,
            allow_open: false,
            ebay: EbayConfig::default(),
        };
        let (router, code) = accounts::build(config, settings).unwrap();
        Self { router, code, dir }
    }

    async fn send(&self, request: Request<Body>) -> Reply {
        let response = self.router.clone().oneshot(request).await.unwrap();
        let (parts, body) = response.into_parts();
        Reply {
            status: parts.status,
            headers: parts.headers,
            body: body.collect().await.unwrap().to_bytes(),
        }
    }

    async fn call(&self, who: &str, method: Method, uri: &str, body: Value) -> Reply {
        let mut request = Request::builder().method(method).uri(uri);
        if !who.is_empty() {
            request = request.header(header::COOKIE, who);
        }
        let body = if body.is_null() {
            Body::empty()
        } else {
            request = request.header(header::CONTENT_TYPE, "application/json");
            body.to_string().into()
        };
        self.send(request.body(body).unwrap()).await
    }

    async fn get(&self, who: &str, uri: &str) -> Reply {
        self.call(who, Method::GET, uri, Value::Null).await
    }

    async fn post(&self, who: &str, uri: &str, body: Value) -> Reply {
        self.call(who, Method::POST, uri, body).await
    }

    async fn delete(&self, who: &str, uri: &str) -> Reply {
        self.call(who, Method::DELETE, uri, Value::Null).await
    }

    async fn form(&self, who: &str, uri: &str, fields: Fields<'_>) -> Reply {
        let mut body = Vec::new();
        for (name, content) in fields {
            let file = if ["file", "body", "mech", "links", "catalog"].contains(name) {
                "; filename=\"x\""
            } else {
                ""
            };
            body.extend_from_slice(
                format!("--B\r\nContent-Disposition: form-data; name=\"{name}\"{file}\r\n\r\n")
                    .as_bytes(),
            );
            body.extend_from_slice(content);
            body.extend_from_slice(b"\r\n");
        }
        body.extend_from_slice(b"--B--\r\n");
        let request = Request::post(uri)
            .header(header::COOKIE, who)
            .header(header::CONTENT_TYPE, "multipart/form-data; boundary=B")
            .header(header::CONTENT_LENGTH, body.len());
        self.send(request.body(body.into()).unwrap()).await
    }

    async fn photo(&self, who: &str) -> String {
        let fields: [(&str, &[u8]); 2] = [("target_type", b"car"), ("file", &jpeg(40, 30))];
        self.form(who, "/api/photos", &fields).await.ok()[0]["id"]
            .as_str()
            .unwrap()
            .to_owned()
    }

    async fn setup(&self, name: &str) -> Cookie {
        let code = self.code.clone().unwrap();
        let body = json!({"code": code, "name": name, "password": PASSWORD});
        cookie(&self.post("", "/api/setup", body).await)
    }

    async fn invite(&self, admin: &str) -> String {
        let link = self.post(admin, "/api/links", json!({})).await.ok();
        token(&link)
    }

    async fn join(&self, admin: &str, name: &str) -> Cookie {
        let token = self.invite(admin).await;
        let body = json!({"token": token, "name": name, "password": PASSWORD});
        cookie(&self.post("", "/api/links/use", body).await)
    }

    async fn login(&self, name: &str, password: &str, address: &str) -> Reply {
        let body = json!({"name": name, "password": password}).to_string();
        let request = Request::post("/api/login")
            .header(header::CONTENT_TYPE, "application/json")
            .header("x-forwarded-for", address);
        self.send(request.body(body.into()).unwrap()).await
    }

    async fn person(&self, admin: &str, name: &str) -> String {
        let list = self.get(admin, "/api/people").await.ok();
        let people = list["people"].as_array().unwrap();
        let person = people.iter().find(|p| p["name"] == name).unwrap();
        person["id"].as_str().unwrap().to_owned()
    }

    async fn state(&self, who: &str) -> Value {
        self.get(who, "/api/state").await.ok()
    }

    /// Folders of all cars.
    fn cars(&self) -> Vec<PathBuf> {
        let folders = |dir: PathBuf| fs::read_dir(dir).unwrap().map(|e| e.unwrap().path());
        folders(self.dir.path().join("users"))
            .flat_map(|user| folders(user.join("cars")))
            .collect()
    }
}

#[track_caller]
fn cookie(reply: &Reply) -> Cookie {
    assert_eq!(reply.status, StatusCode::OK, "{:?}", reply.body);
    let cookie = reply.header("set-cookie");
    cookie.split(';').next().unwrap().to_owned()
}

fn token(link: &Value) -> String {
    let url = link["url"].as_str().unwrap();
    assert!(url.starts_with("https://car.example/"), "{url}");
    url.split_once('#').unwrap().1.to_owned()
}

fn glb(nodes: &[&str]) -> Vec<u8> {
    let nodes: Vec<_> = nodes
        .iter()
        .map(|name| json!({"name": name, "mesh": 0}))
        .collect();
    glb_of(&json!({"asset": {"version": "2.0"}, "meshes": [{"primitives": []}], "nodes": nodes}))
}

fn glb_of(json: &Value) -> Vec<u8> {
    let mut json = json.to_string().into_bytes();
    json.resize(json.len().next_multiple_of(4), b' ');
    let mut out = b"glTF".to_vec();
    out.extend(2u32.to_le_bytes());
    out.extend(u32::try_from(json.len() + 20).unwrap().to_le_bytes());
    out.extend(u32::try_from(json.len()).unwrap().to_le_bytes());
    out.extend(b"JSON");
    out.extend(json);
    out
}

#[tokio::test]
async fn the_first_account_needs_the_code_from_the_log() {
    let site = Site::new();
    let request = |uri: &str| {
        let request = Request::get(uri).header(header::ACCEPT, "text/html");
        request.body(Body::empty()).unwrap()
    };
    assert_eq!(site.send(request("/")).await.header("location"), "/login");
    let reply = site.send(request("/login")).await;
    assert_eq!(reply.header("location"), "/setup");
    assert_eq!(site.get("", "/setup").await.status, StatusCode::OK);

    let body = |code: &str| json!({"code": code, "name": "marcel@b.es", "password": PASSWORD});
    for code in ["", "0000-0000-0000-0000"] {
        let reply = site.post("", "/api/setup", body(code)).await;
        reply.fails(StatusCode::UNAUTHORIZED);
    }
    let code = site.code.clone().unwrap();
    let weak = json!({"code": code, "name": "marcel@b.es", "password": "short"});
    site.post("", "/api/setup", weak)
        .await
        .fails(StatusCode::BAD_REQUEST);
    let reply = site
        .post(
            "",
            "/api/setup",
            body(&code.replace('-', " ").to_lowercase()),
        )
        .await;
    let admin = cookie(&reply);
    let account = site.get(&admin, "/api/account").await.ok();
    assert_eq!(account["name"], "marcel@b.es");
    assert_eq!(account["admin"], true);

    site.post("", "/api/setup", body(&code))
        .await
        .fails(StatusCode::CONFLICT);
    assert_eq!(
        site.send(request("/setup")).await.header("location"),
        "/login"
    );

    let Site { dir, .. } = site;
    let site = Site::start(dir, settings());
    assert!(site.code.is_none());
    site.get(&admin, "/api/state").await.ok();
}

#[tokio::test]
async fn sessions() {
    let site = Site::new();
    let admin = site.setup("Marcel@b.es").await;
    let reply = site.login(" marcel@b.es ", PASSWORD, "").await;
    let set = reply.header("set-cookie").to_owned();
    for attribute in [
        "__Host-e46_session=",
        "; Path=/;",
        "; HttpOnly",
        "; SameSite=Lax",
        "; Secure",
        "Max-Age=7776000",
    ] {
        assert!(set.contains(attribute), "{set}");
    }
    let second = cookie(&reply);
    site.get(&second, "/api/state").await.ok();

    // Neither the tokens nor the password are in the database.
    let secret = second.split_once('=').unwrap().1;
    for file in ["accounts.db", "accounts.db-wal"] {
        let content = fs::read(site.dir.path().join(file)).unwrap();
        for text in [secret, PASSWORD] {
            assert!(!content.windows(text.len()).any(|w| w == text.as_bytes()));
        }
    }

    let reply = site.post(&second, "/api/logout", Value::Null).await;
    assert!(reply.header("set-cookie").contains("Max-Age=0"));
    assert_eq!(reply.header("clear-site-data"), "\"cache\"");
    site.get(&second, "/api/state")
        .await
        .fails(StatusCode::UNAUTHORIZED);
    site.get(&admin, "/api/state").await.ok();

    // A new password ends the other sessions.
    let other = cookie(&site.login("marcel@b.es", PASSWORD, "").await);
    let change = |current: &str, new: &str| json!({"current": current, "new": new});
    let uri = "/api/account/password";
    site.call(
        &admin,
        Method::PUT,
        uri,
        change("wrong", "Battery staple 2!"),
    )
    .await
    .fails(StatusCode::BAD_REQUEST);
    let reply = site
        .call(
            &admin,
            Method::PUT,
            uri,
            change(PASSWORD, "Battery staple 2!"),
        )
        .await;
    let renewed = cookie(&reply);
    for old in [&admin, &other] {
        site.get(old, "/api/state")
            .await
            .fails(StatusCode::UNAUTHORIZED);
    }
    site.login("marcel@b.es", PASSWORD, "")
        .await
        .fails(StatusCode::UNAUTHORIZED);

    let other = cookie(&site.login("marcel@b.es", "Battery staple 2!", "").await);
    site.post(&renewed, "/api/logout-everywhere", Value::Null)
        .await
        .ok();
    for old in [&renewed, &other] {
        site.get(old, "/api/state")
            .await
            .fails(StatusCode::UNAUTHORIZED);
    }
}

#[tokio::test]
async fn guesses_are_limited_per_address_and_per_account() {
    let trusting = Settings {
        proxies: accounts::Proxies::parse("127.0.0.1").unwrap(),
        ..settings()
    };
    let site = Site::with(trusting);
    site.setup("marcel@b.es").await;
    let refused = StatusCode::UNAUTHORIZED;

    // The same answer whether the name exists or not.
    let known = site
        .login("marcel@b.es", "wrong", "203.0.113.1")
        .await
        .fails(refused);
    let unknown = site
        .login("nobody@b.es", "wrong", "203.0.113.1")
        .await
        .fails(refused);
    assert_eq!(known, unknown);
    for _ in 0..8 {
        site.login("nobody@b.es", "wrong", "203.0.113.1")
            .await
            .fails(refused);
    }
    site.login("marcel@b.es", PASSWORD, "203.0.113.1")
        .await
        .fails(StatusCode::TOO_MANY_REQUESTS);
    site.login("marcel@b.es", PASSWORD, "203.0.113.2")
        .await
        .ok();

    for host in 10..29 {
        let address = format!("203.0.113.{host}");
        site.login("marcel@b.es", "wrong", &address)
            .await
            .fails(refused);
    }
    site.login("MARCEL@b.es", PASSWORD, "203.0.113.99")
        .await
        .fails(StatusCode::TOO_MANY_REQUESTS);

    // Nobody is trusted by default: made-up addresses do not help.
    let site = Site::new();
    site.setup("marcel@b.es").await;
    for host in 1..=10 {
        let address = format!("203.0.113.{host}");
        site.login("nobody@b.es", "wrong", &address)
            .await
            .fails(refused);
    }
    site.login("nobody@b.es", "wrong", "203.0.113.50")
        .await
        .fails(StatusCode::TOO_MANY_REQUESTS);
}

fn open_to_all() -> Settings {
    Settings {
        signup: true,
        ..settings()
    }
}

fn register(name: &str) -> Value {
    json!({"name": name, "password": PASSWORD})
}

#[tokio::test]
async fn anybody_can_register_if_the_server_allows_it() {
    let uri = "/api/register";
    let site = Site::new();
    let offer = site.get("", "/api/login").await.ok();
    assert_eq!(offer, json!({"signup": false, "google": false}));
    let refused = StatusCode::FORBIDDEN;
    site.setup("marcel@b.es").await;
    site.post("", uri, register("eva@b.es"))
        .await
        .fails(refused);

    let site = Site::with(open_to_all());
    assert_eq!(site.get("", "/api/login").await.ok()["signup"], true);
    // Whoever has the setup code comes first, or a stranger would shut out the admin.
    site.post("", uri, register("eva@b.es"))
        .await
        .fails(refused);
    let marcel = site.setup("marcel@b.es").await;

    for weak in [
        "Short-1",
        "no upper case 1!",
        "No Number Here!",
        "NoSymbol12345",
    ] {
        let body = json!({"name": "eva@b.es", "password": weak});
        site.post("", uri, body)
            .await
            .fails(StatusCode::BAD_REQUEST);
    }
    site.post("", uri, register("eva"))
        .await
        .fails(StatusCode::BAD_REQUEST);
    let eva = cookie(&site.post("", uri, register("eva@b.es")).await);
    let account = site.get(&eva, "/api/account").await.ok();
    assert_eq!(account["name"], "eva@b.es");
    assert_eq!(account["admin"], false);
    assert_eq!(account["has_password"], true);
    assert_eq!(account["google"], Value::Null);
    site.get(&eva, "/api/people").await.fails(refused);
    site.post(&marcel, "/api/pins", pin()).await.ok();
    assert!(
        site.state(&eva).await["pins"]
            .as_array()
            .unwrap()
            .is_empty()
    );
    site.login("EVA@b.es", PASSWORD, "").await.ok();

    // The limit counts accounts, and taken addresses as well.
    site.post("", uri, register("Eva@B.es"))
        .await
        .fails(StatusCode::CONFLICT);
    for name in ["c1@b.es", "c2@b.es", "c3@b.es"] {
        site.post("", uri, register(name)).await.ok();
    }
    site.post("", uri, register("c4@b.es"))
        .await
        .fails(StatusCode::TOO_MANY_REQUESTS);
    site.login("eva@b.es", PASSWORD, "").await.ok();
}

/// Pretends to be Google's token endpoint: `code` is the claims to put into the token.
async fn fake_google(challenge: Arc<Mutex<String>>) -> Google {
    let token = move |Form(form): Form<Value>| async move {
        assert_eq!(form["grant_type"], "authorization_code");
        assert_eq!(form["client_id"], "id");
        assert_eq!(form["client_secret"], "hush");
        assert_eq!(
            form["redirect_uri"],
            "https://car.example/api/google/callback"
        );
        let verifier = Sha256::digest(form["code_verifier"].as_str().unwrap());
        if BASE64_URL_SAFE_NO_PAD.encode(verifier) != *challenge.lock().unwrap() {
            return Json(json!({"error": "invalid_grant"}));
        }
        let claims = form["code"].as_str().unwrap();
        Json(json!({"id_token": format!("e30.{claims}.x")}))
    };
    let router = Router::new().route("/token", post(token));
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
    let token_url = format!("http://{}/token", listener.local_addr().unwrap());
    tokio::spawn(async move { axum::serve(listener, router).await });
    Google {
        token_url,
        ..Google::new("id".into(), "hush".into())
    }
}

struct Browser {
    site: Site,
    challenge: Arc<Mutex<String>>,
}

impl Browser {
    async fn new(signup: bool) -> Self {
        let challenge = Arc::default();
        let site = Site::with(Settings {
            signup,
            google: Some(fake_google(Arc::clone(&challenge)).await),
            ..settings()
        });
        Self { site, challenge }
    }

    /// Cookie and state.
    async fn start(&self, session: &str) -> (Cookie, String) {
        let reply = self.site.get(session, "/api/google/start").await;
        let set = reply.header("set-cookie");
        assert!(set.starts_with("__Host-e46_google="), "{set}");
        assert!(set.contains("HttpOnly") && set.contains("Secure"), "{set}");
        let url = reply.header("location");
        assert!(url.starts_with("https://accounts.google.com/"), "{url}");
        let secret = set.split([';', '=', '.']).nth(1).unwrap();
        assert!(!url.contains(secret));
        let query = |key: &str| {
            let start = url.split_once(&format!("&{key}=")).unwrap().1;
            start.split('&').next().unwrap().to_owned()
        };
        *self.challenge.lock().unwrap() = query("code_challenge");
        (set.split(';').next().unwrap().to_owned(), query("state"))
    }

    async fn back(&self, cookies: &str, query: &str) -> Reply {
        let uri = format!("/api/google/callback?{query}");
        self.site.get(cookies, &uri).await
    }

    async fn enter(&self, session: &str, claims: Value) -> Reply {
        let (cookie, state) = self.start(session).await;
        let code = BASE64_URL_SAFE_NO_PAD.encode(claims.to_string());
        let query = format!("state={state}&code={code}");
        self.back(&format!("{cookie}; {session}"), &query).await
    }
}

fn claims(sub: &str, email: &str) -> Value {
    json!({
        "iss": "https://accounts.google.com",
        "aud": "id",
        "exp": 4_000_000_000_i64,
        "sub": sub,
        "email": email,
        "email_verified": true,
    })
}

#[track_caller]
fn refused(reply: &Reply, reason: &str) {
    assert_eq!(reply.header("location"), format!("/google#{reason}"));
    let cookies: Vec<_> = reply.headers.get_all("set-cookie").iter().collect();
    assert_eq!(cookies.len(), 1, "only ends the attempt: {cookies:?}");
}

#[track_caller]
fn session(reply: &Reply) -> Cookie {
    assert_eq!(reply.header("location"), "/");
    let cookies = reply.headers.get_all("set-cookie").iter();
    cookies
        .map(|value| value.to_str().unwrap())
        .find(|value| value.starts_with("__Host-e46_session="))
        .and_then(|value| value.split(';').next())
        .expect("a session")
        .to_owned()
}

#[tokio::test]
async fn google() {
    let browser = Browser::new(true).await;
    let site = &browser.site;
    refused(&browser.enter("", claims("1", "eva@b.es")).await, "closed");
    let marcel = site.setup("marcel@b.es").await;
    assert_eq!(site.get("", "/api/login").await.ok()["google"], true);

    let eva = session(&browser.enter("", claims("1", "eva@b.es")).await);
    let account = site.get(&eva, "/api/account").await.ok();
    assert_eq!(account["name"], "eva@b.es");
    assert_eq!(account["admin"], false);
    assert_eq!(account["has_password"], false);
    assert_eq!(account["google"], true);
    let id = account["car"].clone();
    // No password: neither an empty one nor any other works, and Google has to stay.
    for guess in ["", PASSWORD] {
        site.login("eva@b.es", guess, "")
            .await
            .fails(StatusCode::UNAUTHORIZED);
    }
    site.delete(&eva, "/api/account/google")
        .await
        .fails(StatusCode::CONFLICT);
    // The same person after a change of address.
    let again = session(&browser.enter("", claims("1", "new@b.es")).await);
    assert_eq!(site.get(&again, "/api/account").await.ok()["car"], id);

    // The address alone opens nothing: it was never verified here.
    let reply = browser.enter("", claims("2", "Marcel@b.es")).await;
    refused(&reply, "taken");
    // Logged in, it is connected; from then on it opens that account.
    let reply = browser.enter(&marcel, claims("2", "other@b.es")).await;
    assert_eq!(reply.header("location"), "/");
    let same = session(&browser.enter("", claims("2", "other@b.es")).await);
    let account = site.get(&same, "/api/account").await.ok();
    assert_eq!(account["name"], "marcel@b.es");
    let reply = browser.enter(&marcel, claims("1", "eva@b.es")).await;
    refused(&reply, "other");
    let reply = browser.enter(&marcel, claims("3", "third@b.es")).await;
    refused(&reply, "connected");
    site.delete(&marcel, "/api/account/google").await.ok();
    site.get(&same, "/api/state")
        .await
        .fails(StatusCode::UNAUTHORIZED);
    site.get(&marcel, "/api/state").await.ok();
    let reply = browser.enter("", claims("2", "marcel@b.es")).await;
    refused(&reply, "taken");

    let person = format!("/api/people/{}", site.person(&marcel, "eva@b.es").await);
    let body = json!({"disabled": true});
    site.call(&marcel, Method::PATCH, &person, body).await.ok();
    let reply = browser.enter("", claims("1", "eva@b.es")).await;
    refused(&reply, "disabled");
}

/// Somebody registers with the address of another person and connects their own Google.
#[tokio::test]
async fn a_new_password_shuts_out_a_foreign_google_account() {
    let browser = Browser::new(true).await;
    let site = &browser.site;
    let marcel = site.setup("marcel@b.es").await;
    let body = register("eva@b.es");
    let squatter = cookie(&site.post("", "/api/register", body).await);
    let foreign = || claims("666", "squatter@b.es");
    let connected = browser.enter(&squatter, foreign()).await;
    assert_eq!(connected.header("location"), "/");

    let id = site.person(&marcel, "eva@b.es").await;
    let uri = format!("/api/people/{id}/reset");
    let link = site.post(&marcel, &uri, Value::Null).await.ok();
    let body = json!({"token": token(&link), "password": "Battery staple 2!"});
    let eva = cookie(&site.post("", "/api/links/use", body).await);
    let account = |who: Cookie| async move { site.get(&who, "/api/account").await.ok() };
    let own = session(&browser.enter("", foreign()).await);
    assert_eq!(account(own.clone()).await["name"], "squatter@b.es");

    // The same with a password change.
    let reply = browser.enter(&eva, claims("7", "eva@b.es")).await;
    assert_eq!(reply.header("location"), "/");
    assert_eq!(account(eva.clone()).await["google"], true);
    let body = json!({"current": "Battery staple 2!", "new": PASSWORD});
    let reply = site.call(&eva, Method::PUT, "/api/account/password", body);
    let eva = cookie(&reply.await);
    assert_eq!(account(eva.clone()).await["google"], false);

    // Started by Eva, answered after somebody else has logged in at this browser.
    let (flow, state) = browser.start(&eva).await;
    let code = BASE64_URL_SAFE_NO_PAD.encode(claims("8", "x@b.es").to_string());
    let query = format!("state={state}&code={code}");
    for other in ["", &own] {
        let reply = browser.back(&format!("{flow}; {other}"), &query).await;
        refused(&reply, "expired");
    }
}

#[tokio::test]
async fn google_answers_that_are_not_believed() {
    let browser = Browser::new(true).await;
    browser.site.setup("marcel@b.es").await;
    let code = BASE64_URL_SAFE_NO_PAD.encode(claims("1", "eva@b.es").to_string());

    let (cookie, state) = browser.start("").await;
    let good = format!("state={state}&code={code}");
    refused(&browser.back("", &good).await, "expired");
    let foreign = format!("state={}&code={code}", "0".repeat(64));
    refused(&browser.back(&cookie, &foreign).await, "expired");
    let without = format!("code={code}");
    refused(&browser.back(&cookie, &without).await, "expired");
    let denied = format!("state={state}&error=access_denied");
    refused(&browser.back(&cookie, &denied).await, "cancelled");
    // A code that was issued to another browser.
    let _ = browser.start("").await;
    refused(&browser.back(&cookie, &good).await, "trouble");

    for (key, value, reason) in [
        ("iss", json!("https://evil.example"), "trouble"),
        ("aud", json!("another app"), "trouble"),
        ("exp", json!(1), "trouble"),
        ("sub", json!(""), "trouble"),
        ("email_verified", json!(false), "unverified"),
    ] {
        let mut claims = claims("1", "eva@b.es");
        claims[key] = value;
        refused(&browser.enter("", claims).await, reason);
    }

    // By invitation only: Google opens existing accounts, and creates none.
    let browser = Browser::new(false).await;
    browser.site.setup("marcel@b.es").await;
    let reply = browser.enter("", claims("1", "eva@b.es")).await;
    refused(&reply, "closed");
}

#[tokio::test]
async fn invitations_and_what_the_admin_can_do() {
    let site = Site::new();
    let admin = site.setup("marcel@b.es").await;
    let invitation = site.invite(&admin).await;
    let uri = "/api/links/use";
    let join =
        |token: &str, name: &str| json!({"token": token, "name": name, "password": PASSWORD});
    assert_eq!(
        site.post("", "/api/links/open", json!({"token": invitation}))
            .await
            .ok()["name"],
        Value::Null
    );
    for (token, name, status) in [
        ("guess", "eva@b.es", StatusCode::NOT_FOUND),
        (&*invitation, "Marcel@b.es", StatusCode::CONFLICT),
        (&*invitation, "../eva", StatusCode::BAD_REQUEST),
    ] {
        site.post("", uri, join(token, name)).await.fails(status);
    }
    let eva = cookie(&site.post("", uri, join(&invitation, "eva@b.es")).await);
    site.post("", uri, join(&invitation, "otto@b.es"))
        .await
        .fails(StatusCode::NOT_FOUND);

    // Withdrawn before it was used.
    let unused = site.invite(&admin).await;
    let links = site.get(&admin, "/api/links").await.ok();
    assert!(!links.to_string().contains(&unused));
    let id = links[0]["id"].as_str().unwrap();
    let reply = site.delete(&admin, &format!("/api/links/{id}")).await;
    assert_eq!(reply.status, StatusCode::NO_CONTENT);
    site.post("", uri, join(&unused, "otto@b.es"))
        .await
        .fails(StatusCode::NOT_FOUND);

    // Eva is nobody's admin.
    let marcel_id = site.person(&admin, "marcel@b.es").await;
    let eva_id = site.person(&admin, "eva@b.es").await;
    for (method, uri, body) in [
        (Method::GET, "/api/people".to_owned(), Value::Null),
        (
            Method::PATCH,
            format!("/api/people/{marcel_id}"),
            json!({"disabled": true}),
        ),
        (
            Method::DELETE,
            format!("/api/people/{marcel_id}?confirm=marcel@b.es"),
            Value::Null,
        ),
        (
            Method::POST,
            format!("/api/people/{marcel_id}/reset"),
            Value::Null,
        ),
        (Method::GET, "/api/links".to_owned(), Value::Null),
        (Method::POST, "/api/links".to_owned(), json!({})),
        (Method::DELETE, format!("/api/links/{id}"), Value::Null),
    ] {
        let reply = site.call(&eva, method.clone(), &uri, body.clone()).await;
        reply.fails(StatusCode::FORBIDDEN);
        site.call("", method, &uri, body)
            .await
            .fails(StatusCode::UNAUTHORIZED);
    }

    // The admin cannot lock out themselves.
    let own = format!("/api/people/{marcel_id}");
    site.call(&admin, Method::PATCH, &own, json!({"disabled": true}))
        .await
        .fails(StatusCode::BAD_REQUEST);
    site.delete(&admin, &format!("{own}?confirm=marcel@b.es"))
        .await
        .fails(StatusCode::BAD_REQUEST);

    // Disabled: sessions end, the password stops working, the data stays.
    let person = format!("/api/people/{eva_id}");
    site.post(&eva, "/api/pins", pin()).await.ok();
    site.call(&admin, Method::PATCH, &person, json!({"disabled": true}))
        .await
        .ok();
    site.get(&eva, "/api/state")
        .await
        .fails(StatusCode::UNAUTHORIZED);
    site.login("eva@b.es", PASSWORD, "")
        .await
        .fails(StatusCode::UNAUTHORIZED);
    site.call(&admin, Method::PATCH, &person, json!({"disabled": false}))
        .await
        .ok();
    let eva = cookie(&site.login("eva@b.es", PASSWORD, "").await);
    assert_eq!(site.state(&eva).await["pins"].as_array().unwrap().len(), 1);

    // A password link ends the sessions when it is used, not before.
    let link = site
        .post(&admin, &format!("{person}/reset"), Value::Null)
        .await
        .ok();
    let reset = token(&link);
    site.get(&eva, "/api/state").await.ok();
    let opened = site
        .post("", "/api/links/open", json!({"token": reset}))
        .await;
    assert_eq!(opened.ok()["name"], "eva@b.es");
    let new = json!({"token": reset, "name": "marcel@b.es", "password": "Battery staple 2!"});
    let renewed = cookie(&site.post("", uri, new).await);
    assert_eq!(
        site.get(&renewed, "/api/account").await.ok()["name"],
        "eva@b.es"
    );
    site.get(&eva, "/api/state")
        .await
        .fails(StatusCode::UNAUTHORIZED);

    assert_eq!(site.cars().len(), 1);
    site.delete(&admin, &person)
        .await
        .fails(StatusCode::BAD_REQUEST);
    let reply = site
        .delete(&admin, &format!("{person}?confirm=eva@b.es"))
        .await;
    assert_eq!(reply.status, StatusCode::NO_CONTENT);
    site.get(&renewed, "/api/state")
        .await
        .fails(StatusCode::UNAUTHORIZED);
    assert!(site.cars().is_empty(), "the folder is gone");
}

fn pin() -> Value {
    json!({"zone": "hood", "kind": "dent", "pos": [0, 1, 2], "normal": [0, 1, 0]})
}

/// Every route of a car, read from the source, so that a new one cannot be forgotten.
fn routes() -> Vec<String> {
    let mut routes: Vec<String> = [
        include_str!("../src/app.rs"),
        include_str!("../src/accounts/model.rs"),
    ]
    .iter()
    .flat_map(|source| source.split(".route(").skip(1))
    .map(|rest| rest.split('"').nth(1).unwrap().to_owned())
    .collect();
    routes.sort();
    routes
}

#[tokio::test]
async fn nobody_reaches_the_car_of_somebody_else() {
    let site = Site::new();
    let marcel = site.setup("marcel@b.es").await;
    let eva = site.join(&marcel, "eva@b.es").await;

    // Eva has one of everything.
    let photo = site.photo(&eva).await;
    let id = |value: Value| value["id"].to_string().replace('"', "");
    let pin_id = id(site.post(&eva, "/api/pins", pin()).await.ok());
    let event = json!({"part_id": PART, "kind": "replaced", "date": "2026-01-20", "km": 1234});
    let event_id = id(site.post(&eva, "/api/events", event.clone()).await.ok());
    let purchase = json!({"part_id": PART, "unit_cents": 4550, "note": "SECRET"});
    let purchase_id = id(site
        .post(&eva, "/api/purchases", purchase.clone())
        .await
        .ok());
    let part = json!({"zone": "radio", "name": "SECRET"});
    let custom_id = id(site.post(&eva, "/api/custom-parts", part).await.ok());
    let plate = json!({"plate": "SECRET"});
    site.call(&eva, Method::PATCH, "/api/car", plate.clone())
        .await
        .ok();
    let body = glb(&["hood__SECRET"]);
    site.form(&eva, "/api/model", &[("body", &body)]).await.ok();
    let before = site.state(&eva).await;
    let events = site.get(&eva, "/api/events").await.ok();

    let note = json!({"note": "changed"});
    let get = Method::GET;
    let requests: BTreeMap<&str, Vec<(Method, String, Value)>> = BTreeMap::from([
        // These answer for the server, before a car is involved.
        ("/healthz", vec![]),
        ("/login", vec![]),
        ("/api/login", vec![]),
        (
            "/api/catalog",
            vec![(get.clone(), "/api/catalog".into(), Value::Null)],
        ),
        (
            "/api/state",
            vec![(get.clone(), "/api/state".into(), Value::Null)],
        ),
        (
            "/api/car",
            vec![(Method::PATCH, "/api/car".into(), json!({"km": 1}))],
        ),
        (
            "/api/parts/{*part_id}",
            vec![
                (
                    Method::PUT,
                    format!("/api/parts/{PART}"),
                    json!({"status": "watch"}),
                ),
                (
                    Method::PUT,
                    format!("/api/parts/{custom_id}"),
                    json!({"status": "watch"}),
                ),
            ],
        ),
        (
            "/api/events",
            vec![
                (get.clone(), "/api/events".into(), Value::Null),
                (Method::POST, "/api/events".into(), event),
            ],
        ),
        (
            "/api/events/{id}",
            vec![
                (
                    Method::PATCH,
                    format!("/api/events/{event_id}"),
                    note.clone(),
                ),
                (
                    Method::DELETE,
                    format!("/api/events/{event_id}"),
                    Value::Null,
                ),
            ],
        ),
        (
            "/api/purchases",
            vec![
                (get.clone(), "/api/purchases".into(), Value::Null),
                (
                    Method::POST,
                    "/api/purchases".into(),
                    json!({"name": "Oil"}),
                ),
            ],
        ),
        (
            "/api/purchases/{id}",
            vec![
                (
                    Method::PATCH,
                    format!("/api/purchases/{purchase_id}"),
                    note.clone(),
                ),
                (
                    Method::DELETE,
                    format!("/api/purchases/{purchase_id}"),
                    Value::Null,
                ),
            ],
        ),
        (
            "/api/purchases/import",
            vec![(
                Method::POST,
                "/api/purchases/import".into(),
                json!("part\nOil"),
            )],
        ),
        (
            "/api/purchases.csv",
            vec![(get.clone(), "/api/purchases.csv".into(), Value::Null)],
        ),
        (
            "/api/prices",
            vec![(get.clone(), "/api/prices?q=arm".into(), Value::Null)],
        ),
        (
            "/api/settings/ebay",
            vec![
                (get.clone(), "/api/settings/ebay".into(), Value::Null),
                (Method::PUT, "/api/settings/ebay".into(), json!({})),
            ],
        ),
        (
            "/api/settings/shopping",
            vec![(
                Method::PUT,
                "/api/settings/shopping".into(),
                json!({"sort": "price"}),
            )],
        ),
        (
            "/api/settings/look",
            vec![(
                Method::PUT,
                "/api/settings/look".into(),
                json!({"place": "garage", "glass": true, "clear": 10, "mode": "dark"}),
            )],
        ),
        (
            "/api/settings/tune",
            vec![(
                Method::PUT,
                "/api/settings/tune".into(),
                json!({"now": {"paint": "#fff"}}),
            )],
        ),
        (
            "/api/settings/prefs",
            vec![(
                Method::PUT,
                "/api/settings/prefs".into(),
                json!({"tab": "car"}),
            )],
        ),
        (
            "/api/custom-parts",
            vec![(
                Method::POST,
                "/api/custom-parts".into(),
                json!({"zone": "radio", "name": "Module"}),
            )],
        ),
        (
            "/api/custom-parts/{*id}",
            vec![
                (
                    Method::PATCH,
                    format!("/api/custom-parts/{custom_id}"),
                    json!({"notes": "x"}),
                ),
                (
                    Method::DELETE,
                    format!("/api/custom-parts/{custom_id}"),
                    Value::Null,
                ),
            ],
        ),
        ("/api/pins", vec![(Method::POST, "/api/pins".into(), pin())]),
        (
            "/api/pins/{id}",
            vec![
                (Method::PATCH, format!("/api/pins/{pin_id}"), note),
                (Method::DELETE, format!("/api/pins/{pin_id}"), Value::Null),
            ],
        ),
        (
            "/api/photos",
            vec![(Method::POST, "/api/photos".into(), Value::Null)],
        ),
        (
            "/api/photos/{id}",
            vec![
                (
                    Method::PATCH,
                    format!("/api/photos/{photo}"),
                    json!({"caption": "x"}),
                ),
                (Method::DELETE, format!("/api/photos/{photo}"), Value::Null),
            ],
        ),
        (
            "/photos/{file}",
            vec![(get.clone(), format!("/photos/{photo}.jpg"), Value::Null)],
        ),
        (
            "/thumbs/{file}",
            vec![(get.clone(), format!("/thumbs/{photo}.jpg"), Value::Null)],
        ),
        (
            "/api/export",
            vec![(get.clone(), "/api/export".into(), Value::Null)],
        ),
        (
            "/api/import",
            vec![(Method::POST, IMPORT.into(), Value::Null)],
        ),
        (
            "/api/model",
            vec![
                (get.clone(), "/api/model".into(), Value::Null),
                (Method::POST, "/api/model".into(), Value::Null),
                (Method::DELETE, "/api/model".into(), Value::Null),
            ],
        ),
        (
            "/models/{file}",
            vec![
                (get.clone(), "/models/body.glb".into(), Value::Null),
                (get.clone(), "/models/models.json".into(), Value::Null),
            ],
        ),
    ]);
    let listed: Vec<_> = requests.keys().map(|route| route.to_string()).collect();
    assert_eq!(listed, routes(), "every route needs an entry here");

    // Things of Eva that exist only once must not even be found.
    let of_eva = [
        &photo[..],
        &format!("/events/{event_id}"),
        &format!("/purchases/{purchase_id}"),
        &format!("/pins/{pin_id}"),
        &custom_id,
    ];
    let mut order: Vec<_> = requests.values().flatten().collect();
    // Before Marcel creates anything with the same number.
    order.sort_by_key(|(method, ..)| *method == Method::POST);
    for (method, uri, body) in order {
        for stranger in ["", "e46_session=x", "__Host-e46_session=x"] {
            site.call(stranger, method.clone(), uri, body.clone())
                .await
                .fails(StatusCode::UNAUTHORIZED);
        }
        let reply = site.call(&marcel, method.clone(), uri, body.clone()).await;
        assert!(
            !reply.body.windows(6).any(|w| w == b"SECRET"),
            "{method} {uri}"
        );
        if of_eva.iter().any(|id| uri.contains(id)) {
            assert_eq!(reply.status, StatusCode::NOT_FOUND, "{method} {uri}");
        }
    }
    assert_eq!(site.state(&eva).await, before);
    assert!(site.get(&eva, "/models/body.glb").await.body == body);
    assert_eq!(site.get(&eva, "/api/events").await.ok(), events);
    for (who, own) in [(&marcel, false), (&eva, true)] {
        let backup = site.get(who, "/api/export").await.body;
        let mut backup = zip::ZipArchive::new(std::io::Cursor::new(backup)).unwrap();
        let mut manifest = String::new();
        std::io::Read::read_to_string(&mut backup.by_name("backup.json").unwrap(), &mut manifest)
            .unwrap();
        assert_eq!(manifest.contains("SECRET"), own);
    }
    for uri in [
        "/",
        "/index.html",
        "/app/main.js",
        "/enter.html",
        "/data/seed.json",
        "/nope",
    ] {
        site.get("", uri).await.fails(StatusCode::UNAUTHORIZED);
    }
}

#[tokio::test]
async fn a_new_account_starts_empty() {
    let site = Site::new();
    let marcel = site.setup("marcel@b.es").await;
    let state = site.state(&marcel).await;
    assert_eq!(state["car"], json!({}));
    assert_eq!(state["parts"], json!({}));
    for list in ["pins", "photos", "purchases", "custom_parts"] {
        assert_eq!(state[list], json!([]), "{list}");
    }
    let catalog = site.get(&marcel, "/api/catalog").await;
    assert_eq!(catalog.header("cache-control"), "private, no-cache");
    assert_eq!(
        catalog.ok()["car"],
        json!({"name": "BMW E46", "body": "Sedan", "type_code": "AM11"})
    );
    let page = site.get(&marcel, "/").await;
    let page = String::from_utf8(page.body.to_vec()).unwrap();
    assert!(page.contains("<html data-accounts=\"1\" data-car=\""));
}

#[tokio::test]
async fn backups_move_between_phone_and_account() {
    let phone = TestApp::new();
    phone.post("/api/pins", pin()).await.ok();
    phone
        .post(
            "/api/purchases",
            json!({"part_id": PART, "unit_cents": 4550}),
        )
        .await
        .ok();
    phone
        .upload(&[("target_type", "car")], &[&jpeg(60, 40)])
        .await
        .ok();
    let backup = phone.get("/api/export").await.body;

    let site = Site::new();
    let marcel = site.setup("marcel@b.es").await;
    let eva = site.join(&marcel, "eva@b.es").await;
    site.photo(&marcel).await;
    let import = |who: &str, archive: &[u8]| {
        let request = Request::post(IMPORT)
            .header(header::COOKIE, who)
            .header(header::CONTENT_TYPE, "application/zip");
        request.body(Body::from(archive.to_vec())).unwrap()
    };
    site.send(import(&marcel, &backup)).await.ok();
    assert_eq!(site.state(&marcel).await, phone.state().await);
    assert_eq!(site.state(&eva).await["pins"], json!([]));
    let photo = site.state(&marcel).await["photos"][0]["id"].clone();
    let uri = format!("/photos/{}.jpg", photo.as_str().unwrap());
    assert_eq!(
        site.get(&marcel, &uri).await.body,
        phone.get(&uri).await.body
    );
    site.get(&eva, &uri).await.fails(StatusCode::NOT_FOUND);

    let back = site.get(&marcel, "/api/export").await.body;
    let other = TestApp::new();
    other.import(IMPORT, back).await.ok();
    assert_eq!(other.state().await, phone.state().await);
}

#[tokio::test]
async fn several_cars() {
    let site = Site::new();
    let marcel = site.setup("marcel@b.es").await;
    let eva = site.join(&marcel, "eva@b.es").await;
    site.post(&marcel, "/api/pins", pin()).await.ok();
    let first = site.get(&marcel, "/api/account").await.ok()["car"].clone();
    let first = first.as_str().unwrap();

    let new = site
        .post(&marcel, "/api/cars", json!({"name": "Winter"}))
        .await;
    assert_eq!(new.status, StatusCode::CREATED);
    let second = new.json()["id"].as_str().unwrap().to_owned();
    let phone = cookie(&site.login("marcel@b.es", PASSWORD, "").await);
    let open = |id: &str| format!("/api/cars/{id}/open");
    site.post(&marcel, &open(&second), Value::Null).await.ok();
    assert_eq!(site.state(&marcel).await["pins"], json!([]));
    // The other device keeps its car.
    assert_eq!(
        site.state(&phone).await["pins"].as_array().unwrap().len(),
        1
    );

    // A page that still shows the first car must not write to the second.
    let request = Request::post("/api/pins")
        .header(header::COOKIE, &marcel)
        .header(header::CONTENT_TYPE, "application/json")
        .header("x-e46-car", first)
        .body(pin().to_string().into())
        .unwrap();
    site.send(request).await.fails(StatusCode::CONFLICT);
    assert_eq!(site.state(&marcel).await["pins"], json!([]));

    let car = format!("/api/cars/{second}");
    let rename = json!({"name": "Summer"});
    site.call(&marcel, Method::PATCH, &car, rename.clone())
        .await
        .ok();
    let missing = StatusCode::NOT_FOUND;
    site.post(&eva, &open(&second), Value::Null)
        .await
        .fails(missing);
    site.call(&eva, Method::PATCH, &car, rename)
        .await
        .fails(missing);
    site.delete(&eva, &format!("{car}?confirm=Summer"))
        .await
        .fails(missing);
    site.post(&marcel, &open("../x"), Value::Null)
        .await
        .fails(missing);

    site.delete(&marcel, &format!("{car}?confirm=Winter"))
        .await
        .fails(StatusCode::BAD_REQUEST);
    let cars = site.cars().len();
    let reply = site.delete(&marcel, &format!("{car}?confirm=Summer")).await;
    assert_eq!(reply.status, StatusCode::NO_CONTENT);
    assert_eq!(site.cars().len(), cars - 1);
    assert_eq!(
        site.state(&marcel).await["pins"].as_array().unwrap().len(),
        1
    );
    site.delete(&marcel, &format!("/api/cars/{first}?confirm=BMW%20E46"))
        .await
        .fails(StatusCode::BAD_REQUEST);

    for _ in 1..10 {
        site.post(&marcel, "/api/cars", json!({"name": "x"}))
            .await
            .ok();
    }
    site.post(&marcel, "/api/cars", json!({"name": "x"}))
        .await
        .fails(StatusCode::BAD_REQUEST);
}

#[tokio::test]
async fn the_profile_shows_every_car() {
    let site = Site::new();
    let marcel = site.setup("marcel@b.es").await;
    let eva = site.join(&marcel, "eva@b.es").await;
    let data = json!({"plate": "SECRET", "vin": "WBAAM11050XY12345", "built": "1999-07-14", "engine": "M52", "notes": "SECRET 2"});
    site.call(&marcel, Method::PATCH, "/api/car", data)
        .await
        .ok();
    site.post(&marcel, "/api/pins", pin()).await.ok();
    let todo = json!({"status": "todo"});
    site.call(&marcel, Method::PUT, &format!("/api/parts/{PART}"), todo)
        .await
        .ok();
    let name = json!({"name": "Winter"});
    let new = site.post(&marcel, "/api/cars", name).await.json();
    let open = format!("/api/cars/{}/open", new["id"].as_str().unwrap());
    let folders = site.cars().len();

    // The second car has no files before it is opened, and the list creates none.
    let plain = json!({"body": "Sedan", "type_code": "AM11"});
    for round in 0..2 {
        let account = site.get(&marcel, "/api/account").await.ok();
        let since = account["since"].as_str().unwrap();
        assert!(chrono::DateTime::parse_from_rfc3339(since).is_ok());
        let cars = &account["cars"];
        assert_eq!(
            cars[0]["info"],
            json!({"plate": "SECRET", "vin": "WBAAM11050XY12345", "built": "1999-07-14", "engine": "M52", "body": "Sedan", "type_code": "AM11"})
        );
        assert_eq!(
            (&cars[0]["todo"], &cars[0]["damage"]),
            (&json!(1), &json!(1))
        );
        assert_eq!(cars[1]["info"], plain);
        assert_eq!(
            (&cars[1]["todo"], &cars[1]["damage"]),
            (&json!(0), &json!(0))
        );
        if round == 0 {
            assert_eq!(site.cars().len(), folders);
            // From here on the first car is the one that is not open.
            site.post(&marcel, &open, Value::Null).await.ok();
            site.state(&marcel).await;
        }
    }

    // Nothing of it for Eva, and nothing of the car that the built-in catalogue describes.
    let account = site.get(&eva, "/api/account").await.ok();
    assert_eq!(account["cars"].as_array().unwrap().len(), 1);
    assert_eq!(account["cars"][0]["info"], plain);
    assert!(!account.to_string().contains("SECRET"));

    // A broken car does not hide the others.
    for car in site.cars() {
        if car.join("e46.db").exists() {
            fs::write(car.join("catalog.json"), "broken").unwrap();
        }
    }
    let dir = site.dir.path().join("users");
    let user = fs::read_dir(dir)
        .unwrap()
        .map(|e| {
            e.unwrap()
                .path()
                .join("cars")
                .join(new["id"].as_str().unwrap())
        })
        .find(|car| car.exists())
        .unwrap();
    fs::write(user.join("e46.db"), "broken").unwrap();
    let account = site.get(&marcel, "/api/account").await.ok();
    assert_eq!(account["cars"][0]["info"]["plate"], "SECRET");
    assert_eq!(account["cars"][1]["info"], plain);
}

#[tokio::test]
async fn own_models() {
    let site = Site::new();
    let marcel = site.setup("marcel@b.es").await;
    let eva = site.join(&marcel, "eva@b.es").await;
    let uri = "/api/model";
    let builtin = site.get(&eva, "/models/body.glb").await;
    assert_eq!(builtin.header("content-type"), "model/gltf-binary");

    let good = glb(&["hood__panel", "hood__panel_1", "sill__left"]);
    let mut cut = good.clone();
    cut.pop();
    let outside = glb_of(&json!({
        "nodes": [{"name": "hood__panel", "mesh": 0}],
        "buffers": [{"uri": "https://evil.example/x.bin"}],
    }));
    let draco = glb_of(&json!({
        "nodes": [{"name": "hood__panel", "mesh": 0}],
        "extensionsRequired": ["KHR_draco_mesh_compression"],
    }));
    let links = |nodes: Value| json!({ "nodes": nodes }).to_string().into_bytes();
    let bad: &[(&str, Fields)] = &[
        ("not a GLB", &[("body", b"PK\x03\x04 this is a zip file")]),
        ("too short", &[("body", b"glTF")]),
        ("incomplete", &[("body", &cut)]),
        ("other files", &[("body", &outside)]),
        ("KHR_draco", &[("body", &draco)]),
        ("named zone__part", &[("body", &glb(&["Cube.001"]))]),
        ("unknown zones: wing", &[("body", &glb(&["wing__left"]))]),
        (
            "no meshes",
            &[(
                "body",
                &glb_of(&json!({"nodes": [{"name": "hood__panel"}]})),
            )],
        ),
        (
            "not in the model: hood__panel_x",
            &[
                ("body", &good),
                ("links", &links(json!({"hood__panel_x": [PART]}))),
            ],
        ),
        (
            "not in the catalogue: 99/1",
            &[
                ("body", &good),
                ("links", &links(json!({"hood__panel": ["99/1"]}))),
            ],
        ),
        ("models.json: ", &[("links", b"{}")]),
        ("catalog.json: ", &[("catalog", b"{\"car\": {}}")]),
        ("sent twice", &[("body", &good), ("body", &good)]),
        ("whole car", &[("only_body", b"1")]),
        (
            "whole car",
            &[("body", &good), ("mech", &good), ("only_body", b"1")],
        ),
        ("no file", &[]),
    ];
    for (message, fields) in bad {
        let reply = site.form(&marcel, uri, fields).await;
        let error = reply.fails(StatusCode::BAD_REQUEST);
        assert!(error.contains(message), "{message}: {error}");
    }
    let info = site.get(&marcel, uri).await.ok();
    assert_eq!(info["links"], false, "nothing was stored");

    let catalog = json!({
        "car": {"name": "Golf", "body": "Hatchback", "type_code": "1K"},
        "categories": [{"mg": "1", "name": "Body", "diagrams": [
            {"id": "a", "name": "Bonnet", "zone": "hood", "parts": [{"id": "a/1", "name": "Bonnet"}]},
        ]}],
    });
    let catalog = catalog.to_string();
    let result = site
        .form(
            &marcel,
            uri,
            &[
                ("body", &good),
                ("only_body", b"1"),
                ("links", &links(json!({"hood__panel": ["a/1"]}))),
                ("catalog", catalog.as_bytes()),
            ],
        )
        .await
        .ok();
    assert_eq!(result["linked"], 1);
    let model = site.get(&marcel, "/models/models.json").await.ok();
    assert_eq!(model["nodes"], json!({"hood__panel": ["a/1"]}));
    assert_eq!(model["files"].as_array().unwrap().len(), 1);
    assert_eq!(model["files"][0]["bytes"], good.len());
    let file = model["files"][0]["url"].as_str().unwrap();
    let served = site.get(&marcel, file).await;
    assert_eq!(served.body, good);
    assert_eq!(served.header("cache-control"), "private, no-cache");
    let request = Request::get(file)
        .header(header::COOKIE, &marcel)
        .header(header::IF_NONE_MATCH, served.header("etag"));
    let reply = site.send(request.body(Body::empty()).unwrap()).await;
    assert_eq!(reply.status, StatusCode::NOT_MODIFIED);

    // The new catalogue counts at once, for its owner only.
    let status = json!({"status": "todo"});
    let put = |who: String, id: &'static str| {
        let (site, status) = (&site, status.clone());
        async move {
            site.call(&who, Method::PUT, &format!("/api/parts/{id}"), status)
                .await
                .status
        }
    };
    assert_eq!(put(marcel.clone(), "a/1").await, StatusCode::OK);
    assert_eq!(put(marcel.clone(), PART).await, StatusCode::NOT_FOUND);
    assert_eq!(put(eva.clone(), "a/1").await, StatusCode::NOT_FOUND);
    assert_eq!(site.get(&eva, "/models/body.glb").await.body, builtin.body);
    assert_eq!(
        site.get(&eva, "/api/catalog").await.ok()["car"]["name"],
        "BMW E46"
    );

    // Another body: links that lead nowhere go, the others stay.
    let result = site
        .form(&marcel, uri, &[("body", &glb(&["sill__left"]))])
        .await
        .ok();
    assert_eq!(
        (&result["linked"], &result["dropped"]),
        (&json!(0), &json!(1))
    );
    assert_eq!(site.get(&marcel, uri).await.ok()["only_body"], true);

    let reply = site.delete(&marcel, uri).await;
    assert_eq!(reply.status, StatusCode::NO_CONTENT);
    assert_eq!(
        site.get(&marcel, "/models/body.glb").await.body,
        builtin.body
    );
    assert_eq!(put(marcel.clone(), PART).await, StatusCode::OK);
    let car = &site.cars()[0];
    assert!(!car.join("models").exists() && !car.join("catalog.json").exists());
}

#[tokio::test]
async fn storage_is_limited() {
    let site = Site::with(Settings {
        quota: 300 * 1024,
        ..settings()
    });
    let marcel = site.setup("marcel@b.es").await;
    let eva = site.join(&marcel, "eva@b.es").await;
    // The empty database already takes some of it.
    let noise = |seed: u32| {
        let image = image::RgbImage::from_fn(300, 300, |x, y| {
            let v = (x * 7919 + y * 104_729 + seed).wrapping_mul(2_654_435_761);
            image::Rgb([(v >> 8) as u8, (v >> 16) as u8, (v >> 24) as u8])
        });
        let mut out = std::io::Cursor::new(Vec::new());
        image.write_to(&mut out, image::ImageFormat::Png).unwrap();
        out.into_inner()
    };
    let full = StatusCode::INSUFFICIENT_STORAGE;
    let mut last = None;
    for seed in 0..10 {
        let fields: [(&str, &[u8]); 2] = [("target_type", b"car"), ("file", &noise(seed))];
        let reply = site.form(&marcel, "/api/photos", &fields).await;
        if reply.status == full {
            last = Some(reply.fails(full));
            break;
        }
        reply.ok();
    }
    assert!(last.expect("the limit was reached").contains("storage"));
    let big = vec![0; 400 * 1024];
    let reply = site.form(&marcel, "/api/model", &[("body", &big)]).await;
    reply.fails(full);
    let reply = site.form(&marcel, IMPORT, &[("file", &big)]).await;
    reply.fails(full);
    site.photo(&eva).await;

    // Deleting helps.
    let photos = site.state(&marcel).await["photos"].clone();
    for photo in photos.as_array().unwrap() {
        let uri = format!("/api/photos/{}", photo["id"].as_str().unwrap());
        assert_eq!(
            site.delete(&marcel, &uri).await.status,
            StatusCode::NO_CONTENT
        );
    }
    site.photo(&marcel).await;
}

#[tokio::test]
async fn other_sites_cannot_write() {
    let site = Site::new();
    let marcel = site.setup("marcel@b.es").await;
    let request = |headers: &[(&str, &str)]| {
        let mut request = Request::patch("/api/car")
            .header(header::COOKIE, &marcel)
            .header(header::CONTENT_TYPE, "application/json");
        for (name, value) in headers {
            request = request.header(*name, *value);
        }
        request.body(Body::from(r#"{"km": 291000}"#)).unwrap()
    };
    for headers in [
        &[("host", "car.example"), ("origin", "https://evil.example")][..],
        &[("host", "car.example"), ("origin", "null")],
        &[
            ("host", "car.example"),
            ("origin", "http://car.example:443"),
        ],
        // Agrees with Host, but is not the configured site.
        &[("host", "evil.example"), ("origin", "https://evil.example")],
        &[("host", "car.example"), ("sec-fetch-site", "cross-site")],
        &[("host", "car.example"), ("sec-fetch-site", "same-site")],
    ] {
        let reply = site.send(request(headers)).await;
        reply.fails(StatusCode::FORBIDDEN);
    }
    let own = [
        ("host", "car.example"),
        ("origin", "https://car.example"),
        ("sec-fetch-site", "same-origin"),
    ];
    site.send(request(&own)).await.ok();
    site.send(request(&[])).await.ok();
}

#[tokio::test]
async fn command_line() {
    let site = Site::new();
    let data = site.dir.path();
    let run = |args: &[&str]| {
        let args: Vec<String> = args.iter().map(|arg| arg.to_string()).collect();
        cli::run(&args, data)
    };
    run(&["user", "add", "marcel@b.es", "--admin"]).unwrap();
    assert!(run(&["user", "add", "Marcel@b.es"]).is_err(), "taken");
    assert!(run(&["user", "reset", "nobody@b.es"]).is_err());
    assert!(run(&["serve"]).is_err());
    run(&["user", "reset", "marcel@b.es"]).unwrap();
    run(&["user", "list"]).unwrap();
    // Setting up in the browser is over, and there is no password yet.
    site.post(
        "",
        "/api/setup",
        json!({"code": site.code, "name": "eva@b.es", "password": PASSWORD}),
    )
    .await
    .fails(StatusCode::CONFLICT);
    site.login("marcel@b.es", "", "")
        .await
        .fails(StatusCode::UNAUTHORIZED);

    let site = Site::new();
    let marcel = site.setup("marcel@b.es").await;
    let photo = site.photo(&marcel).await;
    site.post(&marcel, "/api/pins", pin()).await.ok();
    let target = tempfile::tempdir().unwrap();
    let args = ["copy".to_owned(), target.path().display().to_string()];
    cli::run(&args, site.dir.path()).unwrap();
    assert!(cli::run(&args, site.dir.path()).is_err(), "not empty");
    let inside = site.dir.path().join("x").display().to_string();
    assert!(cli::run(&["copy".to_owned(), inside], site.dir.path()).is_err());

    // The copy is a working data folder, sessions included.
    let state = site.state(&marcel).await;
    let copy = Site::start(target, settings());
    assert_eq!(copy.state(&marcel).await, state);
    let uri = format!("/photos/{photo}.jpg");
    assert_eq!(copy.get(&marcel, &uri).await.status, StatusCode::OK);
}

/// The phone: an update with accounts in it leaves an old folder as it is.
#[tokio::test]
async fn local_mode_knows_nothing_of_accounts() {
    let mut app = TestApp::with_password(Some("x"));
    let files = |app: &TestApp| {
        let entries = fs::read_dir(app.dir.path()).unwrap();
        let mut names: Vec<_> = entries.map(|e| e.unwrap().file_name()).collect();
        names.sort();
        names
    };
    app.restart(None);
    app.post("/api/pins", pin()).await.ok();
    app.upload(&[("target_type", "car")], &[&jpeg(60, 40)])
        .await
        .ok();
    let (state, before) = (app.state().await, files(&app));
    app.restart(None);
    assert_eq!(app.state().await, state);
    assert_eq!(files(&app), before);
    assert_eq!(state["car"]["km"], 290_000, "the seed still applies");

    for uri in [
        "/api/account",
        "/api/people",
        "/api/links",
        "/api/model",
        "/setup",
    ] {
        app.get(uri).await.fails(StatusCode::NOT_FOUND);
    }
    let page = app.get("/").await;
    assert!(!String::from_utf8_lossy(&page.body).contains("data-accounts"));
    let model = app.get("/models/models.json").await;
    assert_eq!(model.header("cache-control"), "no-cache");
}
