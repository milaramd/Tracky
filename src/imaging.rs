//! Turns untrusted uploads into clean JPEGs. Everything here is CPU bound:
//! call it from the blocking pool.

use std::io::Cursor;

use axum::http::StatusCode;
use chrono::NaiveDate;
use exif::{In, Tag};
use fast_image_resize::{FilterType, ResizeAlg, ResizeOptions, Resizer};
use image::{
    DynamicImage, ImageDecoder, ImageEncoder, ImageFormat, ImageReader, Limits, Rgb, RgbImage,
    codecs::jpeg::JpegEncoder, metadata::Orientation,
};

use crate::error::{ApiError, ApiResult};

const FULL_SIDE: u32 = 4096;
const FULL_QUALITY: u8 = 88;
const THUMB_SIDE: u32 = 480;
const THUMB_QUALITY: u8 = 80;

const MAX_SIDE: u32 = 20_000;
/// Enough for the 108 MP mode of current phones.
const MAX_PIXELS: u64 = 120_000_000;
const MAX_DECODED_BYTES: u64 = 512 * 1024 * 1024;
const MAX_ICC_BYTES: usize = 64 * 1024;

pub struct Processed {
    pub full: Vec<u8>,
    pub thumb: Vec<u8>,
    pub width: u32,
    pub height: u32,
    pub taken_on: Option<NaiveDate>,
}

struct Decoded {
    image: DynamicImage,
    icc: Option<Vec<u8>>,
    taken_on: Option<NaiveDate>,
    has_metadata: bool,
}

/// Re-encodes an upload: upright, at most 4096 px, no metadata but the colour profile.
pub fn process(bytes: &[u8]) -> ApiResult<Processed> {
    let decoded = decode(bytes, sniff(bytes)?)?;
    encode(decoded, None)
}

/// Like `process`, but keeps files this app wrote itself bit for bit, so a round
/// trip through a backup does not lose quality.
pub fn restore(bytes: Vec<u8>) -> ApiResult<Processed> {
    let format = sniff(&bytes)?;
    let decoded = decode(&bytes, format)?;
    let ours = format == ImageFormat::Jpeg
        && !decoded.has_metadata
        && decoded.image.width().max(decoded.image.height()) <= FULL_SIDE;
    encode(decoded, ours.then_some(bytes))
}

fn sniff(bytes: &[u8]) -> ApiResult<ImageFormat> {
    if is_heif(bytes) {
        return Err(unsupported(
            "HEIC/HEIF photos are not supported, export or share the photo as JPEG \
             (iPhone: Settings > Camera > Formats > Most Compatible)",
        ));
    }
    match image::guess_format(bytes) {
        Ok(format @ (ImageFormat::Jpeg | ImageFormat::Png | ImageFormat::WebP)) => Ok(format),
        _ => Err(unsupported("only JPEG, PNG and WebP photos are supported")),
    }
}

fn is_heif(bytes: &[u8]) -> bool {
    const BRANDS: [&[u8]; 10] = [
        b"heic", b"heix", b"heim", b"heis", b"hevc", b"hevx", b"hevm", b"hevs", b"mif1", b"msf1",
    ];
    bytes.get(4..8) == Some(b"ftyp") && bytes.get(8..12).is_some_and(|b| BRANDS.contains(&b))
}

fn unsupported(message: &str) -> ApiError {
    ApiError::new(StatusCode::UNSUPPORTED_MEDIA_TYPE, message)
}

fn undecodable(err: image::ImageError) -> ApiError {
    match err {
        image::ImageError::Limits(_) => too_many_pixels(),
        err => ApiError::bad_request(format!("cannot decode the photo: {err}")),
    }
}

fn too_many_pixels() -> ApiError {
    ApiError::too_large("the photo has too many pixels (120 megapixels at most)")
}

fn decode(bytes: &[u8], format: ImageFormat) -> ApiResult<Decoded> {
    let mut limits = Limits::default();
    limits.max_image_width = Some(MAX_SIDE);
    limits.max_image_height = Some(MAX_SIDE);
    limits.max_alloc = Some(MAX_DECODED_BYTES);

    let mut reader = ImageReader::with_format(Cursor::new(bytes), format);
    reader.limits(limits);
    let mut decoder = reader.into_decoder().map_err(undecodable)?;
    let (width, height) = decoder.dimensions();
    if u64::from(width) * u64::from(height) > MAX_PIXELS
        || decoder.total_bytes() > MAX_DECODED_BYTES
    {
        return Err(too_many_pixels());
    }

    // Broken metadata is no reason to refuse a photo.
    let orientation = decoder.orientation().unwrap_or(Orientation::NoTransforms);
    let exif = decoder.exif_metadata().unwrap_or(None);
    let icc = decoder
        .icc_profile()
        .unwrap_or(None)
        .filter(|icc| is_rgb_profile(icc));
    let has_metadata = exif.is_some()
        || !matches!(decoder.xmp_metadata(), Ok(None))
        || !matches!(decoder.iptc_metadata(), Ok(None));

    let image = DynamicImage::from_decoder(decoder).map_err(undecodable)?;
    let mut image = fit(DynamicImage::ImageRgb8(flatten(image)), FULL_SIDE)?;
    image.apply_orientation(orientation);
    Ok(Decoded {
        image,
        icc,
        taken_on: exif.and_then(capture_date),
        has_metadata,
    })
}

/// The output is always RGB, a grey or CMYK profile would not apply to it.
fn is_rgb_profile(icc: &[u8]) -> bool {
    icc.len() <= MAX_ICC_BYTES && icc.get(16..20) == Some(b"RGB ")
}

/// JPEG has no alpha channel: put transparent images on white.
fn flatten(image: DynamicImage) -> RgbImage {
    if !image.color().has_alpha() {
        return image.into_rgb8();
    }
    let rgba = image.into_rgba8();
    let mut rgb = RgbImage::new(rgba.width(), rgba.height());
    for (from, to) in rgba.pixels().zip(rgb.pixels_mut()) {
        let [r, g, b, alpha] = from.0.map(u32::from);
        *to = Rgb([r, g, b].map(|c| ((c * alpha + 255 * (255 - alpha)) / 255) as u8));
    }
    rgb
}

/// Scales down to `side`, never up.
fn fit(image: DynamicImage, side: u32) -> ApiResult<DynamicImage> {
    let longest = image.width().max(image.height());
    if longest <= side {
        return Ok(image);
    }
    let scale = |length: u32| {
        let scaled = f64::from(length) * f64::from(side) / f64::from(longest);
        (scaled.round() as u32).max(1)
    };
    let mut resized = DynamicImage::new_rgb8(scale(image.width()), scale(image.height()));
    let options = ResizeOptions::new().resize_alg(ResizeAlg::Convolution(FilterType::Lanczos3));
    Resizer::new().resize(&image, &mut resized, &options)?;
    Ok(resized)
}

fn encode(decoded: Decoded, original: Option<Vec<u8>>) -> ApiResult<Processed> {
    let Decoded {
        image,
        icc,
        taken_on,
        ..
    } = decoded;
    let (width, height) = (image.width(), image.height());
    let full = match original {
        Some(original) => original,
        None => jpeg(&image, FULL_QUALITY, icc.as_deref())?,
    };
    let thumb = jpeg(&fit(image, THUMB_SIDE)?, THUMB_QUALITY, icc.as_deref())?;
    Ok(Processed {
        full,
        thumb,
        width,
        height,
        taken_on,
    })
}

fn jpeg(image: &DynamicImage, quality: u8, icc: Option<&[u8]>) -> ApiResult<Vec<u8>> {
    let mut out = Vec::new();
    let mut encoder = JpegEncoder::new_with_quality(&mut out, quality);
    if let Some(icc) = icc {
        encoder.set_icc_profile(icc.to_vec())?;
    }
    encoder.encode_image(image)?;
    Ok(out)
}

fn capture_date(raw: Vec<u8>) -> Option<NaiveDate> {
    // WebP files often keep the JPEG style prefix.
    let raw = match raw.strip_prefix(b"Exif\0\0") {
        Some(tiff) => tiff.to_vec(),
        None => raw,
    };
    let exif = exif::Reader::new()
        .continue_on_error(true)
        .read_raw(raw)
        .or_else(|err| err.distill_partial_result(|_| {}))
        .ok()?;
    [Tag::DateTimeOriginal, Tag::DateTimeDigitized, Tag::DateTime]
        .into_iter()
        .filter_map(|tag| exif.get_field(tag, In::PRIMARY))
        .find_map(|field| {
            let exif::Value::Ascii(lines) = &field.value else {
                return None;
            };
            let taken = exif::DateTime::from_ascii(lines.first()?).ok()?;
            NaiveDate::from_ymd_opt(taken.year.into(), taken.month.into(), taken.day.into())
        })
        .filter(|date| crate::input::date("taken_on", *date).is_ok())
}
