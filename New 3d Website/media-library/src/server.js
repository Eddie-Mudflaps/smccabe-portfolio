/**
 * server.js — Media Library Express application
 *
 * Routes:
 *  GET  /                          → redirect to /admin
 *  GET  /admin                     → admin UI (HTML)
 *  POST /api/login                 → create session
 *  POST /api/logout                → destroy session
 *  GET  /api/me                    → auth status
 *
 *  POST /api/upload                → [auth] upload + process asset
 *  GET  /api/assets                → [auth] list all assets
 *  GET  /api/assets/public         → [open] list public assets
 *  GET  /api/assets/:id            → [auth] get one
 *  PATCH /api/assets/:id           → [auth] update metadata
 *  DELETE /api/assets/:id          → [auth] delete + remove files
 *  GET  /api/tags                  → [open] tag list
 *  GET  /api/stats                 → [auth] library stats
 *
 *  GET  /m/:slug                   → serve asset (xl variant by default)
 *  GET  /m/:slug/:variant          → serve specific variant
 */

require('dotenv').config();
const express  = require('express');
const session  = require('express-session');
const multer   = require('multer');
const bcrypt   = require('bcryptjs');
const path     = require('path');
const fs       = require('fs');
const { nanoid } = require('nanoid');
const slugify  = require('slugify');

const {
  insertAsset, getAssetBySlug, getAssetById,
  listAssets, updateAsset, deleteAsset,
  getTags, getStats,
} = require('./db');

const {
  processUpload, detectType,
  processedDir, originalsDir, STORAGE_PATH,
} = require('./processor');

// ── App setup ─────────────────────────────────────────────────────────────────
const app  = express();
const PORT = parseInt(process.env.PORT || '3000', 10);

app.use(express.json());
app.use(express.urlencoded({ extended: true }));

// Sessions
app.use(session({
  secret:            process.env.SESSION_SECRET || 'dev-secret-change-me',
  resave:            false,
  saveUninitialized: false,
  cookie: {
    maxAge:   7 * 24 * 60 * 60 * 1000,  // 7 days
    httpOnly: true,
    secure:   process.env.NODE_ENV === 'production',
    sameSite: 'lax',
  },
}));

// Serve admin UI
app.use(express.static(path.join(__dirname, '../public')));

// ── Multer (temp upload storage) ──────────────────────────────────────────────
const tmpDir = path.join(STORAGE_PATH, 'tmp');
fs.mkdirSync(tmpDir, { recursive: true });

const upload = multer({
  dest: tmpDir,
  limits: { fileSize: (parseInt(process.env.MAX_UPLOAD_MB || '500', 10)) * 1024 * 1024 },
});

// ── Auth helpers ──────────────────────────────────────────────────────────────
const ADMIN_USER = process.env.ADMIN_USERNAME || 'admin';
// Store hashed password in memory at startup
const ADMIN_HASH = bcrypt.hashSync(process.env.ADMIN_PASSWORD || 'change_me_now', 10);

function requireAuth(req, res, next) {
  if (req.session?.authenticated) return next();
  res.status(401).json({ error: 'Authentication required' });
}

// ── Slug generation ───────────────────────────────────────────────────────────
function makeSlug(project, title) {
  const date = new Date().toISOString().slice(0, 7);       // YYYY-MM
  const proj  = slugify(project || 'asset', { lower: true, strict: true }).slice(0, 24);
  const titl  = slugify(title   || 'file',  { lower: true, strict: true }).slice(0, 32);
  const uid   = nanoid(6);
  return `${date}-${proj}-${titl}-${uid}`;
}

// ── Auth routes ───────────────────────────────────────────────────────────────
app.get('/', (req, res) => res.redirect('/admin'));

app.post('/api/login', async (req, res) => {
  const { username, password } = req.body;
  if (!username || !password)
    return res.status(400).json({ error: 'Username and password required' });

  if (username !== ADMIN_USER || !(await bcrypt.compare(password, ADMIN_HASH)))
    return res.status(401).json({ error: 'Invalid credentials' });

  req.session.authenticated = true;
  res.json({ ok: true });
});

app.post('/api/logout', (req, res) => {
  req.session.destroy(() => res.json({ ok: true }));
});

app.get('/api/me', (req, res) => {
  res.json({ authenticated: !!req.session?.authenticated });
});

// ── Upload ────────────────────────────────────────────────────────────────────
app.post('/api/upload', requireAuth, upload.single('file'), async (req, res) => {
  if (!req.file) return res.status(400).json({ error: 'No file provided' });

  try {
    const { title, description, project, tags, is_public } = req.body;
    const tagList = tags
      ? (Array.isArray(tags) ? tags : tags.split(',').map(t => t.trim()).filter(Boolean))
      : [];

    const slug = makeSlug(project, title || path.parse(req.file.originalname).name);

    // Process the file (resize/convert/extract)
    const processed = await processUpload(
      req.file.path,
      slug,
      req.file.mimetype,
      req.file.originalname,
    );

    const asset = insertAsset({
      slug,
      title:             title || path.parse(req.file.originalname).name,
      description:       description || '',
      project:           project || '',
      type:              processed.type,
      mimetype:          req.file.mimetype,
      original_filename: req.file.originalname,
      size_bytes:        req.file.size,
      width:             processed.width,
      height:            processed.height,
      duration_s:        processed.duration_s,
      is_public:         is_public === 'true' || is_public === true || is_public === '1',
      tags:              tagList,
      exif:              processed.exif || {},
      variants:          processed.variants || {},
    });

    res.status(201).json({ asset, url: assetUrl(asset) });
  } catch (err) {
    console.error('Upload error:', err);
    res.status(500).json({ error: err.message });
  }
});

// ── Asset CRUD ────────────────────────────────────────────────────────────────
app.get('/api/assets', requireAuth, (req, res) => {
  const { type, project, search } = req.query;
  const assets = listAssets({ type, project, search });
  res.json(assets.map(a => ({ ...a, url: assetUrl(a) })));
});

app.get('/api/assets/public', (req, res) => {
  const assets = listAssets({ publicOnly: true });
  res.json(assets.map(a => ({ ...a, url: assetUrl(a) })));
});

app.get('/api/assets/:id', requireAuth, (req, res) => {
  const asset = getAssetById(parseInt(req.params.id));
  if (!asset) return res.status(404).json({ error: 'Not found' });
  res.json({ ...asset, url: assetUrl(asset) });
});

app.patch('/api/assets/:id', requireAuth, (req, res) => {
  const id = parseInt(req.params.id);
  const existing = getAssetById(id);
  if (!existing) return res.status(404).json({ error: 'Not found' });

  const { title, description, project, tags, is_public } = req.body;
  const tagList = tags
    ? (Array.isArray(tags) ? tags : tags.split(',').map(t => t.trim()).filter(Boolean))
    : existing.tags;

  const updated = updateAsset(id, {
    title:       title       !== undefined ? title       : existing.title,
    description: description !== undefined ? description : existing.description,
    project:     project     !== undefined ? project     : existing.project,
    is_public:   is_public   !== undefined ? (is_public === 'true' || is_public === true || is_public === '1') : existing.is_public,
    tags:        tagList,
  });
  res.json({ ...updated, url: assetUrl(updated) });
});

app.delete('/api/assets/:id', requireAuth, (req, res) => {
  const id = parseInt(req.params.id);
  const asset = deleteAsset(id);
  if (!asset) return res.status(404).json({ error: 'Not found' });

  // Delete files from disk
  const files = Object.values(asset.variants || {});
  files.forEach(filename => {
    if (!filename) return;
    // Try both processed and originals dirs
    [processedDir(), originalsDir()].forEach(dir => {
      const fp = path.join(dir, filename);
      if (fs.existsSync(fp)) fs.unlink(fp, () => {});
    });
  });

  res.json({ ok: true, deleted: asset.slug });
});

// ── Tags & Stats ──────────────────────────────────────────────────────────────
app.get('/api/tags', (req, res) => res.json(getTags()));
app.get('/api/stats', requireAuth, (req, res) => res.json(getStats()));

// ── Media serving ─────────────────────────────────────────────────────────────
// GET /m/:slug          → serve xl (image) or original (other)
// GET /m/:slug/:variant → serve named variant
app.get('/m/:slug', (req, res) => serveAsset(req, res, null));
app.get('/m/:slug/:variant', (req, res) => serveAsset(req, res, req.params.variant));

function serveAsset(req, res, requestedVariant) {
  const asset = getAssetBySlug(req.params.slug);

  if (!asset) return res.status(404).send('Asset not found');

  // Access control: private assets → 403 for unauthenticated
  if (!asset.is_public && !req.session?.authenticated) {
    return res.status(403).send('This asset is private');
  }

  const variant = requestedVariant || bestVariant(asset);
  const filename = asset.variants[variant];

  if (!filename) {
    // Fall back to original if requested variant doesn't exist
    const orig = asset.variants.original;
    if (!orig) return res.status(404).send('Variant not found');
    return sendFile(res, asset.type, path.join(originalsDir(), orig));
  }

  // WebP variants live in processedDir; originals in originalsDir
  const isOriginal = variant === 'original';
  const filePath = isOriginal
    ? path.join(originalsDir(), filename)
    : path.join(processedDir(), filename);

  sendFile(res, asset.type, filePath);
}

function bestVariant(asset) {
  if (asset.type === 'image') return 'xl';
  if (asset.type === 'video') return 'original';
  return 'original';
}

function sendFile(res, type, filePath) {
  if (!fs.existsSync(filePath)) return res.status(404).send('File not found on disk');

  // Cache control: public assets get long-lived cache
  res.setHeader('Cache-Control', 'public, max-age=31536000, immutable');
  res.sendFile(path.resolve(filePath));
}

// ── URL helper ────────────────────────────────────────────────────────────────
function assetUrl(asset) {
  const base = (process.env.BASE_URL || '').replace(/\/$/, '');
  return `${base}/m/${asset.slug}`;
}

// ── Start ─────────────────────────────────────────────────────────────────────
app.listen(PORT, () => {
  console.log(`\n🎛  Media Library running on http://localhost:${PORT}`);
  console.log(`   Storage: ${STORAGE_PATH}`);
  console.log(`   Admin:   http://localhost:${PORT}/admin\n`);
});
