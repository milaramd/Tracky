mod common;

use axum::http::StatusCode;
use common::{PART, TestApp, jpeg, phone_jpeg, png};
use serde_json::{Value, json};

const CAR: &[(&str, &str)] = &[("target_type", "car")];

#[tokio::test]
async fn phone_photo_is_upright_dated_and_clean() {
    let original = phone_jpeg(80, 40);
    let exif = exif::Reader::new()
        .read_from_container(&mut std::io::Cursor::new(&original))
        .unwrap();
    assert!(
        exif.get_field(exif::Tag::GPSLatitude, exif::In::PRIMARY)
            .is_some(),
        "the fixture has to carry a position"
    );

    let app = TestApp::new();
    let photos = app
        .upload(
            &[
                ("target_type", "part"),
                ("target_id", PART),
                ("caption", "worn"),
            ],
            &[&original],
        )
        .await
        .ok();
    let photo = &photos[0];
    assert_eq!(photo["taken_on"], "2024-05-17");
    assert_eq!(photo["caption"], "worn");
    assert_eq!(
        (&photo["width"], &photo["height"]),
        (&json!(40), &json!(80))
    );
    assert_eq!(app.state().await["photos"], photos);

    let id = photo["id"].as_str().unwrap();
    for dir in ["photos", "thumbs"] {
        let reply = app.get(&format!("/{dir}/{id}.jpg")).await;
        assert_eq!(reply.status, StatusCode::OK);
        assert_eq!(reply.header("content-type"), "image/jpeg");
        assert!(reply.header("cache-control").contains("immutable"));
        assert!(!reply.body.windows(4).any(|w| w == b"Exif"));
        assert!(
            exif::Reader::new()
                .read_from_container(&mut std::io::Cursor::new(&reply.body))
                .is_err()
        );

        // Orientation 6 turns the picture clockwise: left (red) ends up on top.
        let image = image::load_from_memory(&reply.body).unwrap().into_rgb8();
        assert_eq!(image.dimensions(), (40, 80));
        let [top, bottom] = [image.get_pixel(20, 10).0, image.get_pixel(20, 70).0];
        assert!(top[0] > 150 && top[2] < 100, "{top:?}");
        assert!(bottom[2] > 150 && bottom[0] < 100, "{bottom:?}");
    }
}

#[tokio::test]
async fn given_date_wins_over_exif() {
    let app = TestApp::new();
    let fields = [("target_type", "car"), ("taken_on", "2023-01-02")];
    let photos = app.upload(&fields, &[&phone_jpeg(8, 8)]).await.ok();
    assert_eq!(photos[0]["taken_on"], "2023-01-02");
}

#[tokio::test]
async fn large_photos_are_scaled_down() {
    let app = TestApp::new();
    let photos = app
        .upload(CAR, &[&jpeg(5000, 1000), &png(60, 30)])
        .await
        .ok();
    assert_eq!(photos[0]["width"], 4096);
    assert_eq!(photos[0]["height"], 819);
    assert_eq!(photos[1]["width"], 60);
    let uri = format!("/thumbs/{}.jpg", photos[0]["id"].as_str().unwrap());
    let thumb = image::load_from_memory(&app.get(&uri).await.body).unwrap();
    assert_eq!((thumb.width(), thumb.height()), (480, 96));
}

#[tokio::test]
async fn heic_is_refused_with_advice() {
    let app = TestApp::new();
    let heic = b"\0\0\0\x18ftypheic\0\0\0\0mif1heic".as_slice();
    let message = app
        .upload(CAR, &[heic])
        .await
        .fails(StatusCode::UNSUPPORTED_MEDIA_TYPE);
    assert!(message.contains("HEIC") && message.contains("JPEG"));
}

#[tokio::test]
async fn one_bad_file_refuses_the_whole_upload() {
    let app = TestApp::new();
    let good = jpeg(20, 20);
    for (bad, status) in [
        (b"<svg/>".as_slice(), StatusCode::UNSUPPORTED_MEDIA_TYPE),
        (b"\xff\xd8\xff\xe0garbage", StatusCode::BAD_REQUEST),
    ] {
        app.upload(CAR, &[&good, bad]).await.fails(status);
    }
    app.upload(&[], &[&good])
        .await
        .fails(StatusCode::BAD_REQUEST);
    app.upload(CAR, &[]).await.fails(StatusCode::BAD_REQUEST);
    app.upload(&[("target_type", "pin"), ("target_id", "7")], &[&good])
        .await
        .fails(StatusCode::NOT_FOUND);
    assert_eq!(app.state().await["photos"], json!([]));
    assert!(app.stored_files().is_empty());
    let leftovers = std::fs::read_dir(app.dir.path())
        .unwrap()
        .filter(|entry| {
            let name = entry.as_ref().unwrap().file_name();
            name.to_string_lossy().starts_with(".staging")
        })
        .count();
    assert_eq!(leftovers, 0);
}

#[tokio::test]
async fn huge_dimensions_are_refused_before_decoding() {
    let app = TestApp::new();
    let mut bomb = png(1, 1);
    // Width and height in the IHDR chunk, then its checksum.
    bomb[16..24].copy_from_slice(&[0, 0, 0x4e, 0x20, 0, 0, 0x4e, 0x20]);
    let crc = crc32(&bomb[12..29]).to_be_bytes();
    bomb[29..33].copy_from_slice(&crc);
    app.upload(CAR, &[&bomb])
        .await
        .fails(StatusCode::PAYLOAD_TOO_LARGE);
}

fn crc32(data: &[u8]) -> u32 {
    !data.iter().fold(!0, |crc, byte| {
        (0..8).fold(crc ^ u32::from(*byte), |crc, _| {
            (crc >> 1) ^ (0xedb8_8320 * (crc & 1))
        })
    })
}

#[tokio::test]
async fn photos_are_edited_and_deleted() {
    let app = TestApp::new();
    let pin = app
        .post(
            "/api/pins",
            json!({"zone": "hood", "kind": "chip", "pos": [0, 1, 2], "normal": [0, 1, 0]}),
        )
        .await
        .ok();
    let photos = app.upload(CAR, &[&jpeg(20, 20), &jpeg(20, 20)]).await.ok();
    let [first, second] = [0, 1].map(|i| photos[i]["id"].as_str().unwrap().to_owned());

    let uri = format!("/api/photos/{first}");
    let photo = app
        .patch(
            &uri,
            json!({"target_type": "pin", "target_id": pin["id"], "caption": "chip"}),
        )
        .await
        .ok();
    assert_eq!(photo["target_id"], pin["id"].to_string());
    app.patch(&uri, json!({"target_id": "999"}))
        .await
        .fails(StatusCode::NOT_FOUND);

    app.delete(&format!("/api/photos/{second}")).await;
    assert_eq!(app.state().await["photos"], json!([photo]));
    assert_eq!(app.stored_files().len(), 2);
    app.get(&format!("/photos/{second}.jpg"))
        .await
        .fails(StatusCode::NOT_FOUND);
    app.get("/photos/..%2Fe46.db")
        .await
        .fails(StatusCode::NOT_FOUND);

    app.delete(&format!("/api/pins/{}", pin["id"])).await;
    assert_eq!(app.state().await["photos"], Value::Array(vec![]));
    assert!(app.stored_files().is_empty());
}
