# Deploy Media Library (Immich)

## Step 1: SSH into VPS

```bash
ssh sean@YOUR_VPS_IP
```

## Step 2: Create directories and copy files

```bash
mkdir -p ~/media-uploads
mkdir -p ~/docker/media-library
```

## Step 3: Upload the docker-compose.yml and .env

On your LOCAL machine, from the `media-library` folder:

```bash
scp docker-compose.yml sean@YOUR_VPS_IP:~/docker/media-library/
scp .env.example sean@YOUR_VPS_IP:~/docker/media-library/.env
```

## Step 4: Edit the .env on the VPS

```bash
ssh sean@YOUR_VPS_IP
cd ~/docker/media-library
nano .env
```

Change these values:
- `DB_PASSWORD` — generate one: `openssl rand -base64 24`
- `JWT_SECRET` — generate one: `openssl rand -base64 32`
- Leave everything else as-is

## Step 5: Start Immich

```bash
cd ~/docker/media-library
docker compose up -d
```

First run takes 3-5 minutes (pulling images). Check status with:
```bash
docker compose ps
docker compose logs -f immich-server
```

## Step 6: Update Caddyfile to proxy to Immich

```bash
sudo nano /etc/caddy/Caddyfile
```

Find the `media.smccabe-marketing.com` block and replace it with:

```
media.smccabe-marketing.com {
    reverse_proxy localhost:3003
    encode gzip
}
```

Then restart Caddy:
```bash
sudo systemctl restart caddy
```

## Step 7: Create your admin account

1. Go to https://media.smccabe-marketing.com
2. First visitor gets to create the admin account
3. Use your email: seanmccabedesign@gmail.com
4. Set a strong password

## Done!

Immich is now running at https://media.smccabe-marketing.com

---

## Using the Processing Pipeline (on your local machine)

### Install dependencies (once):
```bash
bash install-pipeline.sh
```

### Process a single file:
```bash
python3 process.py ~/Desktop/logo.png --category branding --desc logo-primary
# Output: 20260403_branding_logo-primary_v01.png (with copyright metadata)
```

### Process a whole folder:
```bash
python3 process.py ~/Downloads/project-photos/ --category portfolio
# Prompts for descriptor per file, or add --desc to apply same descriptor to all
```

### Preview without writing files:
```bash
python3 process.py ~/Downloads/ --dry-run
```

### Batch with same category and descriptor:
```bash
python3 process.py ~/Desktop/synth-screenshots/ --category synth --desc interface
# Outputs: 20260403_synth_interface_v01.webp, v02.webp, etc.
```

### Then upload to Immich:
Drag processed files into the Immich web UI, or use the mobile app to sync directly.
The Immich CLI also supports batch imports if you want to automate that part.

---

## File naming convention

```
YYYYMMDD_[category]_[descriptor]_v[##].[ext]
```

Valid categories:
- portfolio, branding, synth, dashboard, personal
- reference, video, document, texture, icon, screenshot, raw

Examples:
```
20260403_portfolio_hero-banner_v01.webp
20260403_branding_logo-dark-bg_v01.svg
20260403_synth_sequencer-ui_v01.webp
20260403_reference_moodboard-retro_v01.webp
```
