//! Pictures of PlexUX, made once and kept (started by resources/lib/artwork.py for a batch, ends with it).
//!
//! stdin, one per line                stdout, in the same order
//! logo\t<source>\t<target.png>       ok | <reason>      cut to its visible part, at most 800 x 310
//! blur\t<source>\t<target.jpg>       ok | <reason>      blurred, and <target.jpg>-tiled.jpg: mirrored to all sides
use image::codecs::{jpeg::JpegEncoder, png};
use image::imageops::{self, FilterType};
use image::{DynamicImage, ImageEncoder, ImageReader, RgbImage, RgbaImage};
use std::error::Error;
use std::io::{self, BufRead, Write};
use std::{fs, panic};

type Result<T> = std::result::Result<T, Box<dyn Error>>;

const LOGO: (u32, u32) = (800, 310);
const BLUR_WORK: u32 = 160;       // blurred at this size: nothing finer is left of the picture anyway
const BLUR_OUT: u32 = 320;        // longest side of the result
const BLUR: f32 = 0.125;          // standard deviation, as a part of the longest side

fn open(path: &str) -> Result<DynamicImage> {
    Ok(ImageReader::open(path)?.with_guessed_format()?.decode()?)
}

/// Written next to the target and renamed: Kodi never sees half a file.
fn save(target: &str, write: impl FnOnce(&mut Vec<u8>) -> Result<()>) -> Result<()> {
    let mut data = Vec::new();
    write(&mut data)?;
    let part = format!("{target}.{}", std::process::id());     // two programs may make the same picture
    fs::write(&part, data)?;
    Ok(fs::rename(part, target)?)
}

fn save_jpeg(image: &RgbImage, target: &str) -> Result<()> {
    save(target, |out| Ok(JpegEncoder::new_with_quality(out, 92).encode_image(image)?))
}

/// (left, top, width, height) of everything that is not (nearly) transparent
fn visible(image: &RgbaImage) -> Option<(u32, u32, u32, u32)> {
    let (mut left, mut top, mut right, mut bottom) = (u32::MAX, u32::MAX, 0, 0);
    for (x, y, pixel) in image.enumerate_pixels() {
        if pixel[3] > 8 {
            left = left.min(x);
            top = top.min(y);
            right = right.max(x);
            bottom = bottom.max(y);
        }
    }
    (left != u32::MAX).then(|| (left, top, right - left + 1, bottom - top + 1))
}

fn fit(size: (u32, u32), limit: (u32, u32)) -> (u32, u32) {
    let scale = (limit.0 as f32 / size.0 as f32).min(limit.1 as f32 / size.1 as f32);
    (((size.0 as f32 * scale).round() as u32).max(1), ((size.1 as f32 * scale).round() as u32).max(1))
}

fn logo(image: &DynamicImage) -> Result<RgbaImage> {
    let image = image.to_rgba8();
    let (x, y, w, h) = visible(&image).ok_or("empty picture")?;
    let cut = imageops::crop_imm(&image, x, y, w, h).to_image();
    if w <= LOGO.0 && h <= LOGO.1 {
        return Ok(cut);
    }
    let (w, h) = fit((w, h), LOGO);
    Ok(imageops::resize(&cut, w, h, FilterType::Triangle))
}

/// One direction of a Gaussian blur; the picture goes on with its edge pixels.
fn blur_lines(source: &[f32], out: &mut [f32], (count, length): (usize, usize), (next, step): (usize, usize), kernel: &[f32]) {
    let radius = kernel.len() / 2;
    let mut line = vec![0f32; length + 2 * radius];
    for n in 0..count {
        for channel in 0..3 {
            let start = n * next + channel;
            for (i, value) in line.iter_mut().enumerate() {
                *value = source[start + i.saturating_sub(radius).min(length - 1) * step];
            }
            for i in 0..length {
                out[start + i * step] = line[i..i + kernel.len()].iter().zip(kernel).map(|(a, b)| a * b).sum();
            }
        }
    }
}

fn blur(image: &DynamicImage) -> RgbImage {
    let size = (image.width(), image.height());
    let (w, h) = fit(size, (BLUR_WORK, BLUR_WORK));
    let small = image.thumbnail_exact(w, h).to_rgb8();
    let sigma = BLUR * BLUR_WORK as f32;
    let radius = (3.0 * sigma).ceil() as i32;
    let mut kernel: Vec<f32> = (-radius..=radius).map(|i| (-((i * i) as f32) / (2.0 * sigma * sigma)).exp()).collect();
    let sum: f32 = kernel.iter().sum();
    kernel.iter_mut().for_each(|k| *k /= sum);
    let (columns, rows) = (w as usize, h as usize);
    let source: Vec<f32> = small.as_raw().iter().map(|&v| v as f32).collect();
    let (mut across, mut done) = (source.clone(), source.clone());
    blur_lines(&source, &mut across, (rows, columns), (columns * 3, 3), &kernel);
    blur_lines(&across, &mut done, (columns, rows), (3, columns * 3), &kernel);
    let blurred = RgbImage::from_raw(w, h, done.iter().map(|v| v.round() as u8).collect()).expect("same size");
    let (w, h) = fit(size, (BLUR_OUT, BLUR_OUT));
    imageops::resize(&blurred, w, h, FilterType::Triangle)
}

/// Twice as large: the picture is the upper right quarter, mirrored down and (stretched) to the left, so that a
/// background that shows only this quarter sharp goes on without a seam.
fn tiled(image: &RgbImage) -> RgbImage {
    let (w, h) = image.dimensions();
    RgbImage::from_fn(w * 2, h * 2, |x, y| {
        let y = if y < h { y } else { 2 * h - 1 - y };
        *image.get_pixel(if x >= w { x - w } else { (w - 1 - x) / 2 }, y)
    })
}

fn run(line: &str) -> Result<()> {
    let mut parts = line.split('\t');
    let (kind, source, target) = (parts.next(), parts.next().ok_or("source")?, parts.next().ok_or("target")?);
    match kind {
        Some("logo") => {
            let logo = logo(&open(source)?)?;
            save(target, |out| {
                let encoder = png::PngEncoder::new_with_quality(out, png::CompressionType::Fast, png::FilterType::Up);
                Ok(encoder.write_image(logo.as_raw(), logo.width(), logo.height(), image::ExtendedColorType::Rgba8)?)
            })
        }
        Some("blur") => {
            let blurred = blur(&open(source)?);
            save_jpeg(&tiled(&blurred), &format!("{target}-tiled.jpg"))?;
            save_jpeg(&blurred, target)
        }
        _ => Err("unknown request".into()),
    }
}

fn main() -> io::Result<()> {
    panic::set_hook(Box::new(|_| {}));        // a broken picture is an answer, not the end of the batch
    let mut output = io::stdout().lock();
    for line in io::stdin().lock().lines() {
        let line = line?;
        let answer = match panic::catch_unwind(|| run(&line).map_err(|e| e.to_string())) {
            Ok(Ok(())) => "ok".to_owned(),
            Ok(Err(reason)) => reason.replace('\n', " "),
            Err(_) => "damaged picture".to_owned(),
        };
        writeln!(output, "{answer}")?;
        output.flush()?;
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use image::{Rgb, Rgba};

    #[test]
    fn logo_loses_its_border_only() {
        let mut picture = RgbaImage::new(400, 200);
        for (x, y) in [(50, 60), (249, 159)] {
            picture.put_pixel(x, y, Rgba([255, 255, 255, 255]));
        }
        assert_eq!(logo(&picture.into()).unwrap().dimensions(), (200, 100));
        assert!(logo(&RgbaImage::new(10, 10).into()).is_err());
        assert_eq!(logo(&RgbaImage::from_pixel(1600, 400, Rgba([1, 2, 3, 255])).into()).unwrap().dimensions(), (800, 200));
    }

    #[test]
    fn blur_keeps_brightness_and_shape() {
        let picture = RgbImage::from_fn(640, 360, |x, _| if x < 320 { Rgb([0, 0, 0]) } else { Rgb([200, 100, 50]) });
        let out = blur(&picture.into());
        assert_eq!(out.dimensions(), (320, 180));
        let middle = out.get_pixel(160, 90);
        assert!((95..=105).contains(&middle[0]), "{middle:?}");
        assert!(out.get_pixel(2, 90)[0] < 20 && out.get_pixel(317, 90)[0] > 180);
        assert_eq!(blur(&RgbImage::from_pixel(64, 36, Rgb([10, 20, 30])).into()).get_pixel(5, 5), &Rgb([10, 20, 30]));
    }

    #[test]
    fn tiles_have_no_seam() {
        let picture = RgbImage::from_fn(32, 18, |x, y| Rgb([x as u8 * 4, y as u8 * 4, 0]));
        let tile = tiled(&picture);
        assert_eq!(tile.dimensions(), (64, 36));
        for y in 0..36 {
            assert_eq!(tile.get_pixel(31, y), tile.get_pixel(32, y));
        }
        for x in 0..64 {
            assert_eq!(tile.get_pixel(x, 17), tile.get_pixel(x, 18));
        }
    }
}
