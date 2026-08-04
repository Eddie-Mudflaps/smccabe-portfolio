/**
 * processor.js — Media processing pipeline
 *
 * Images  → Sharp: resize to 5 named variants, convert to WebP, extract EXIF
 * Videos  → FFmpeg: extract poster frame at 1s, store original
 * Docs    → Passthrough: copy to storage, no processing
 * Design  → Passthrough: copy to storage, no processing
 */

const sharp = require('sharp');
const exifr = require('exifr');
const ffmpeg = require('fluent-ffmpeg');
const path = require('path');
const fs = require('fs');
const { promisify } = require('util');

const copyFile = promisify(fs.copyFile);

const STORAGE_PATH = process.env.STORAGE_PATH || path.join(__dirname, '../storage');

// ── Image variant sizes ───────────────────────────────────────────────────────
// All output as WebP quality 85 (great compression, universal browser support)
const IMAGE_VARIANTS = {
  xl: { width: 2560, fit: 'inside' },        // Retina full-width / hero
  lg: { width: 1920, fit: 'inside' },        // Standard full-width
  md: { width: 1200, fit: 'inside' },        // Grid / card layout
  sm: { width: 600,  fit: 'inside' },        // Thumbnail / sidebar
  sq: { width: 400,  height: 400, fit: 'cover' },  // Square crop (social/avatar)
};

// ── File type detection ───────────────────────────────────────────────────────
const IMAGE_MIMES = new Set([
  'image/jpeg','image/jpg','image/png','image/webp',
  'image/gif','image/tiff','image/heic','image/heif',
  'image/avif','image/svg+xml',
]);
const VIDEO_MIMES = new Set([
  'video/mp4','video/quicktime','video/webm',
  'video/x-msvideo','video/x-matroska','video/mpeg',
]);
const DOC_MIMES = new Set([
  'application/pdf','application/msword',
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  'text/plain','text/markdown',
]);
const DESIGN_MIMES = new Set([
  'image/svg+xml','model/gltf+json','model/gltf-binary',
  'application/octet-stream', // .glb, .obj etc.
]);
const DESIGN_EXTS = new Set(['.glb','.gltf','.obj','.fbx','.blend','.fig','.sketch','.xd','.svg']);

function detectType(mimetype, originalname) {
  const ext = path.extname(originalname).toLowerCase();
  if (DESIGN_EXTS.has(ext)) return 'design';
  if (IMAGE_MIMES.has(mimetype)) return 'image';
  if (VIDEO_MIMES.has(mimetype)) return 'video';
  if (DOC_MIMES.has(mimetype)) return 'document';
  return 'other';
}

// ── Directory helpers ─────────────────────────────────────────────────────────
function ensureDir(dirPath) {
  fs.mkdirSync(dirPath, { recursive: true });
}

function processedDir() {
  const dir = path.join(STORAGE_PATH, 'processed');
  ensureDir(dir);
  return dir;
}

function originalsDir() {
  const dir = path.join(STORAGE_PATH, 'originals');
  ensureDir(dir);
  return dir;
}

// ── Image processing ──────────────────────────────────────────────────────────
async function processImage(inputPath, slug) {
  const outDir = processedDir();
  const origDir = originalsDir();
  const variants = {};

  // Extract EXIF before processing (sharp strips it from outputs)
  let exif = {};
  try {
    const rawExif = await exifr.parse(inputPath, {
      tiff: true, exif: true, gps: true, ifd0: true,
      translateValues: true, translateKeys: true,
    });
    if (rawExif) {
      // Sanitize — remove huge binary blobs, keep useful fields
      exif = Object.fromEntries(
        Object.entries(rawExif).filter(([k, v]) =>
          typeof v !== 'object' || (v && !Buffer.isBuffer(v))
        )
      );
    }
  } catch (_) {}

  // Read metadata for dimensions
  const meta = await sharp(inputPath).metadata();

  // Generate each named variant
  for (const [name, opts] of Object.entries(IMAGE_VARIANTS)) {
    const outFile = `${slug}-${name}.webp`;
    const outPath = path.join(outDir, outFile);
    try {
      await sharp(inputPath)
        .rotate()                                           // auto-orient via EXIF
        .resize(opts.width, opts.height || null, {
          fit: opts.fit,
          withoutEnlargement: true,
        })
        .webp({ quality: 85, effort: 4 })
        .toFile(outPath);
      variants[name] = outFile;
    } catch (err) {
      console.error(`Variant ${name} failed for ${slug}:`, err.message);
    }
  }

  // Store original (lossless copy)
  const origExt = path.extname(inputPath).toLowerCase() || '.bin';
  const origFile = `${slug}-original${origExt}`;
  await copyFile(inputPath, path.join(origDir, origFile));
  variants.original = origFile;

  return {
    variants,
    exif,
    width:  meta.width  || null,
    height: meta.height || null,
  };
}

// ── Video processing ──────────────────────────────────────────────────────────
function extractVideoPoster(inputPath, slug) {
  return new Promise((resolve, reject) => {
    const outDir = processedDir();
    const posterFile = `${slug}-poster.webp`;
    const posterPath = path.join(outDir, posterFile);
    const tmpPng = path.join(STORAGE_PATH, 'tmp', `${slug}-poster.png`);

    ensureDir(path.join(STORAGE_PATH, 'tmp'));

    ffmpeg(inputPath)
      .seekInput(1)           // grab frame at 1-second mark
      .frames(1)
      .output(tmpPng)
      .on('end', async () => {
        try {
          await sharp(tmpPng).webp({ quality: 85 }).toFile(posterPath);
          fs.unlink(tmpPng, () => {});
          resolve(posterFile);
        } catch (e) {
          reject(e);
        }
      })
      .on('error', reject)
      .run();
  });
}

function getVideoDuration(inputPath) {
  return new Promise((resolve) => {
    ffmpeg.ffprobe(inputPath, (err, meta) => {
      if (err || !meta) return resolve(null);
      resolve(meta.format?.duration || null);
    });
  });
}

async function processVideo(inputPath, slug) {
  const origDir = originalsDir();
  const ext = path.extname(inputPath).toLowerCase() || '.mp4';
  const origFile = `${slug}-original${ext}`;
  await copyFile(inputPath, path.join(origDir, origFile));

  const variants = { original: origFile };
  const duration_s = await getVideoDuration(inputPath);

  try {
    const posterFile = await extractVideoPoster(inputPath, slug);
    variants.poster = posterFile;
  } catch (e) {
    console.warn('Poster extraction failed:', e.message);
  }

  return { variants, duration_s, width: null, height: null, exif: {} };
}

// ── Document / Design passthrough ─────────────────────────────────────────────
async function processGeneric(inputPath, slug) {
  const origDir = originalsDir();
  const ext = path.extname(inputPath).toLowerCase() || '.bin';
  const origFile = `${slug}-original${ext}`;
  await copyFile(inputPath, path.join(origDir, origFile));
  return {
    variants: { original: origFile },
    width: null, height: null, duration_s: null, exif: {},
  };
}

// ── Main entry point ──────────────────────────────────────────────────────────
async function processUpload(tmpPath, slug, mimetype, originalname) {
  const type = detectType(mimetype, originalname);

  let result;
  switch (type) {
    case 'image':
      result = await processImage(tmpPath, slug);
      break;
    case 'video':
      result = await processVideo(tmpPath, slug);
      break;
    default:
      result = await processGeneric(tmpPath, slug);
  }

  // Clean up tmp upload
  fs.unlink(tmpPath, () => {});

  return { type, ...result };
}

// ── Public URL helpers ─────────────────────────────────────────────────────────
function variantUrl(slug, variant) {
  const BASE = process.env.BASE_URL || '';
  return `${BASE}/m/${slug}/${variant}`;
}

function defaultUrl(slug) {
  const BASE = process.env.BASE_URL || '';
  return `${BASE}/m/${slug}`;
}

module.exports = {
  processUpload,
  detectType,
  variantUrl,
  defaultUrl,
  processedDir,
  originalsDir,
  STORAGE_PATH,
};
