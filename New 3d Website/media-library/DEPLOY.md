# Media Library — Deploy Guide

## First-time setup

### 1. Create your `.env`
```bash
cp .env.example .env
```
Edit `.env` — at minimum set:
- `ADMIN_PASSWORD` — something strong, not `change_me_now`
- `SESSION_SECRET` — run `node -e "console.log(require('crypto').randomBytes(32).toString('hex'))"` locally to generate one
- `BASE_URL=https://media.smccabe-marketing.com`

### 2. Add the Caddy block
SSH into the VPS and append (or paste) the contents of `Caddyfile.snippet` into your Caddy config:
```bash
ssh root@YOUR_VPS_IP
nano /etc/caddy/Caddyfile   # or wherever your config lives
# paste the block from Caddyfile.snippet
caddy reload --config /etc/caddy/Caddyfile
```

### 3. Make sure caddy-net exists
The container joins `caddy-net` so Caddy can reach it by name. If that network doesn't exist yet:
```bash
docker network create caddy-net
```
If your Caddy container was started with a different network name, update the `networks:` section in `docker-compose.yml` to match.

### 4. Deploy
```bash
chmod +x deploy.sh
./deploy.sh
```
The script will:
- Rsync all source files to `/opt/media-library` on the VPS (excluding node_modules, storage, data)
- Upload your local `.env` separately
- Run `docker compose up -d --build` on the VPS

---

## Subsequent deploys
Same command: `./deploy.sh`. Docker layer caching makes rebuilds fast when only source files change.

---

## Data lives in named volumes
- `media-storage` → `/app/storage` — all uploaded files (originals + processed variants)
- `media-db` → `/app/data` — SQLite database

These volumes survive `docker compose down` and rebuilds. To back them up:
```bash
# On VPS
docker run --rm \
  -v media-storage:/data \
  -v $(pwd):/backup \
  alpine tar czf /backup/media-storage-$(date +%Y%m%d).tar.gz -C /data .
```

---

## URL structure
| URL | What it does |
|-----|-------------|
| `https://media.smccabe-marketing.com/admin` | Admin UI — login required |
| `https://media.smccabe-marketing.com/m/{slug}` | Serve asset (xl for images, original for everything else) |
| `https://media.smccabe-marketing.com/m/{slug}/sm` | Specific variant (xl, lg, md, sm, sq, original, poster) |
| `https://media.smccabe-marketing.com/api/assets/public` | Public asset list (JSON — for portfolio integration) |

Private assets return `403` to unauthenticated requests — the URL is valid but access-controlled.

---

## Portfolio integration
To embed a public image on your portfolio site:
```html
<img src="https://media.smccabe-marketing.com/m/2026-04-portfolio-hero-abc123/md"
     alt="Project hero"
     loading="lazy">
```
Use `/md` (1200px) for grid cards, `/xl` for hero images, `/sm` for thumbnails.

For a full public asset list (to build a dynamic gallery elsewhere):
```js
const res = await fetch('https://media.smccabe-marketing.com/api/assets/public');
const assets = await res.json();
```
