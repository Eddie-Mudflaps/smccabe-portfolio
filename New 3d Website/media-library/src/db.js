/**
 * db.js — SQLite database layer
 * Schema: assets, tags, sessions
 */

const Database = require('better-sqlite3');
const path = require('path');
const fs = require('fs');

const DB_PATH = process.env.DB_PATH || path.join(__dirname, '../data/media.db');

// Ensure directory exists
fs.mkdirSync(path.dirname(DB_PATH), { recursive: true });

const db = new Database(DB_PATH);

// ── Pragma settings for performance ──────────────────────────────────────────
db.pragma('journal_mode = WAL');
db.pragma('foreign_keys = ON');
db.pragma('synchronous = NORMAL');

// ── Schema ────────────────────────────────────────────────────────────────────
db.exec(`
  CREATE TABLE IF NOT EXISTS assets (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    slug        TEXT    UNIQUE NOT NULL,
    title       TEXT    NOT NULL,
    description TEXT    DEFAULT '',
    project     TEXT    DEFAULT '',
    type        TEXT    NOT NULL CHECK(type IN ('image','video','document','design','other')),
    mimetype    TEXT    NOT NULL,
    original_filename TEXT NOT NULL,
    size_bytes  INTEGER NOT NULL DEFAULT 0,
    width       INTEGER,
    height      INTEGER,
    duration_s  REAL,
    is_public   INTEGER NOT NULL DEFAULT 0,
    tags        TEXT    NOT NULL DEFAULT '[]',   -- JSON array of strings
    exif        TEXT    NOT NULL DEFAULT '{}',   -- JSON object
    variants    TEXT    NOT NULL DEFAULT '{}',   -- JSON: {xl, lg, md, sm, sq, original, poster}
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at  TEXT    NOT NULL DEFAULT (datetime('now'))
  );

  CREATE INDEX IF NOT EXISTS idx_assets_slug    ON assets(slug);
  CREATE INDEX IF NOT EXISTS idx_assets_project ON assets(project);
  CREATE INDEX IF NOT EXISTS idx_assets_type    ON assets(type);
  CREATE INDEX IF NOT EXISTS idx_assets_public  ON assets(is_public);
  CREATE INDEX IF NOT EXISTS idx_assets_created ON assets(created_at DESC);

  CREATE TABLE IF NOT EXISTS tags (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    name  TEXT UNIQUE NOT NULL,
    count INTEGER NOT NULL DEFAULT 0
  );
`);

// ── Prepared statements ───────────────────────────────────────────────────────

const stmts = {
  insert: db.prepare(`
    INSERT INTO assets (slug, title, description, project, type, mimetype,
      original_filename, size_bytes, width, height, duration_s,
      is_public, tags, exif, variants)
    VALUES (@slug, @title, @description, @project, @type, @mimetype,
      @original_filename, @size_bytes, @width, @height, @duration_s,
      @is_public, @tags, @exif, @variants)
  `),

  getById: db.prepare('SELECT * FROM assets WHERE id = ?'),
  getBySlug: db.prepare('SELECT * FROM assets WHERE slug = ?'),

  listAll: db.prepare(`
    SELECT * FROM assets ORDER BY created_at DESC
  `),

  listPublic: db.prepare(`
    SELECT * FROM assets WHERE is_public = 1 ORDER BY created_at DESC
  `),

  listByProject: db.prepare(`
    SELECT * FROM assets WHERE project = ? ORDER BY created_at DESC
  `),

  listByType: db.prepare(`
    SELECT * FROM assets WHERE type = ? ORDER BY created_at DESC
  `),

  search: db.prepare(`
    SELECT * FROM assets
    WHERE (title LIKE ? OR description LIKE ? OR project LIKE ? OR tags LIKE ?)
    ORDER BY created_at DESC
  `),

  update: db.prepare(`
    UPDATE assets
    SET title       = @title,
        description = @description,
        project     = @project,
        is_public   = @is_public,
        tags        = @tags,
        updated_at  = datetime('now')
    WHERE id = @id
  `),

  updateVariants: db.prepare(`
    UPDATE assets SET variants = @variants, updated_at = datetime('now') WHERE id = @id
  `),

  delete: db.prepare('DELETE FROM assets WHERE id = ?'),

  tagUpsert: db.prepare(`
    INSERT INTO tags (name, count) VALUES (?, 1)
    ON CONFLICT(name) DO UPDATE SET count = count + 1
  `),

  tagDecrement: db.prepare(`
    UPDATE tags SET count = MAX(0, count - 1) WHERE name = ?
  `),

  tagsAll: db.prepare('SELECT * FROM tags WHERE count > 0 ORDER BY count DESC'),

  stats: db.prepare(`
    SELECT
      COUNT(*) as total,
      SUM(CASE WHEN type='image' THEN 1 ELSE 0 END) as images,
      SUM(CASE WHEN type='video' THEN 1 ELSE 0 END) as videos,
      SUM(CASE WHEN type='document' THEN 1 ELSE 0 END) as documents,
      SUM(CASE WHEN type='design' THEN 1 ELSE 0 END) as designs,
      SUM(CASE WHEN is_public=1 THEN 1 ELSE 0 END) as public_count,
      SUM(size_bytes) as total_bytes
    FROM assets
  `),
};

// ── Public API ─────────────────────────────────────────────────────────────────

function insertAsset(data) {
  const result = stmts.insert.run({
    slug:              data.slug,
    title:             data.title || data.original_filename,
    description:       data.description || '',
    project:           data.project || '',
    type:              data.type,
    mimetype:          data.mimetype,
    original_filename: data.original_filename,
    size_bytes:        data.size_bytes || 0,
    width:             data.width || null,
    height:            data.height || null,
    duration_s:        data.duration_s || null,
    is_public:         data.is_public ? 1 : 0,
    tags:              JSON.stringify(data.tags || []),
    exif:              JSON.stringify(data.exif || {}),
    variants:          JSON.stringify(data.variants || {}),
  });

  // Index tags
  const tags = data.tags || [];
  tags.forEach(tag => stmts.tagUpsert.run(tag.toLowerCase().trim()));

  return stmts.getById.get(result.lastInsertRowid);
}

function getAssetBySlug(slug) {
  const row = stmts.getBySlug.get(slug);
  return row ? parseAsset(row) : null;
}

function getAssetById(id) {
  const row = stmts.getById.get(id);
  return row ? parseAsset(row) : null;
}

function listAssets({ type, project, search, publicOnly } = {}) {
  let rows;
  if (search) {
    const q = `%${search}%`;
    rows = stmts.search.all(q, q, q, q);
  } else if (type) {
    rows = stmts.listByType.all(type);
  } else if (project) {
    rows = stmts.listByProject.all(project);
  } else if (publicOnly) {
    rows = stmts.listPublic.all();
  } else {
    rows = stmts.listAll.all();
  }
  return rows.map(parseAsset);
}

function updateAsset(id, data) {
  // Sync tag counts: remove old tags, add new ones
  const existing = getAssetById(id);
  if (existing) {
    const oldTags = existing.tags || [];
    const newTags = data.tags || [];
    oldTags.forEach(t => stmts.tagDecrement.run(t.toLowerCase().trim()));
    newTags.forEach(t => stmts.tagUpsert.run(t.toLowerCase().trim()));
  }

  stmts.update.run({
    id,
    title:       data.title,
    description: data.description || '',
    project:     data.project || '',
    is_public:   data.is_public ? 1 : 0,
    tags:        JSON.stringify(data.tags || []),
  });
  return getAssetById(id);
}

function updateVariants(id, variants) {
  stmts.updateVariants.run({ id, variants: JSON.stringify(variants) });
}

function deleteAsset(id) {
  const asset = getAssetById(id);
  if (!asset) return null;
  (asset.tags || []).forEach(t => stmts.tagDecrement.run(t.toLowerCase().trim()));
  stmts.delete.run(id);
  return asset;
}

function getTags() {
  return stmts.tagsAll.all();
}

function getStats() {
  return stmts.stats.get();
}

// Parse JSON fields from SQLite row
function parseAsset(row) {
  return {
    ...row,
    tags:     JSON.parse(row.tags || '[]'),
    exif:     JSON.parse(row.exif || '{}'),
    variants: JSON.parse(row.variants || '{}'),
    is_public: row.is_public === 1,
  };
}

module.exports = {
  db,
  insertAsset,
  getAssetBySlug,
  getAssetById,
  listAssets,
  updateAsset,
  updateVariants,
  deleteAsset,
  getTags,
  getStats,
};
