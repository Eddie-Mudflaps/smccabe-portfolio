# VPS Deploy — Step by Step

Everything below is copy-paste. Do these in order.

---

## STEP 1: DNS Setup (do this FIRST — takes time to propagate)

Go to your domain registrar (wherever you bought smccabe-marketing.com) and add these DNS records:

```
Type: A    Name: @                  Value: YOUR_VPS_IP
Type: A    Name: *                  Value: YOUR_VPS_IP
Type: A    Name: www                Value: YOUR_VPS_IP
```

The wildcard `*` record covers synth.smccabe-marketing.com, dash.smccabe-marketing.com, etc.

---

## STEP 2: SSH into your VPS

Open your terminal and run:

```bash
ssh root@YOUR_VPS_IP
```

Enter your root password when prompted.

---

## STEP 3: Upload and run the setup script

Option A — Paste directly (recommended):
1. Open the file `vps-setup.sh` from this folder
2. Copy the ENTIRE contents
3. In your SSH terminal, run:

```bash
cat > /tmp/vps-setup.sh << 'ENDOFSCRIPT'
```

4. Paste the script contents
5. Type `ENDOFSCRIPT` and press Enter
6. Then run:

```bash
chmod +x /tmp/vps-setup.sh && bash /tmp/vps-setup.sh
```

Option B — If you have the file locally:

```bash
scp vps-setup.sh root@YOUR_VPS_IP:/tmp/
ssh root@YOUR_VPS_IP "chmod +x /tmp/vps-setup.sh && bash /tmp/vps-setup.sh"
```

---

## STEP 4: Note the SSH key output

At the end of the script, it will print an SSH public key. Copy it.

Go to GitHub → Settings → SSH and GPG keys → New SSH key
- Title: "VPS smccabe-marketing"
- Key: paste the key
- Click "Add SSH key"

---

## STEP 5: Set up GitHub repository

On GitHub, create a new repository called `smccabe-portfolio`.

On your LOCAL machine (not the VPS), from the `portfolio` folder:

```bash
cd portfolio
git init
git add .
git commit -m "Initial portfolio setup"
git branch -M main
git remote add origin git@github.com:YOUR_GITHUB_USERNAME/smccabe-portfolio.git
git push -u origin main
```

---

## STEP 6: Add GitHub Secrets for auto-deploy

Go to your GitHub repo → Settings → Secrets and variables → Actions → New repository secret

Add these four secrets:

| Name       | Value                                   |
|------------|-----------------------------------------|
| VPS_HOST   | YOUR_VPS_IP                           |
| VPS_USER   | sean                                    |
| VPS_KEY    | (your VPS private SSH key — see below)  |
| DOMAIN     | smccabe-marketing.com                   |

To get the VPS_KEY, on your LOCAL machine:

```bash
ssh sean@YOUR_VPS_IP "cat ~/.ssh/id_ed25519"
```

Copy the entire output (including the BEGIN/END lines) into the VPS_KEY secret.

---

## STEP 7: First deploy from VPS

SSH into the VPS as your new user:

```bash
ssh sean@YOUR_VPS_IP
```

Then clone and deploy:

```bash
cd ~/projects
git clone git@github.com:YOUR_GITHUB_USERNAME/smccabe-portfolio.git
cd smccabe-portfolio
npm install
npm run build
sudo rsync -av --delete dist/ /var/www/smccabe-marketing.com/
```

---

## STEP 8: Verify

Visit these URLs (may take a few minutes for SSL to provision):

- https://smccabe-marketing.com — main portfolio
- https://synth.smccabe-marketing.com — synth placeholder
- https://dash.smccabe-marketing.com — dashboard placeholder
- https://media.smccabe-marketing.com — media library placeholder
- https://lab.smccabe-marketing.com — lab placeholder

---

## After initial setup — future deploys

Just push to GitHub:

```bash
git add .
git commit -m "Update portfolio"
git push
```

GitHub Actions handles the rest automatically.

---

## Adding a new subdomain project later

1. Add a service to `docker/docker-compose.yml`
2. Add a block to `/etc/caddy/Caddyfile` on the VPS
3. Run `sudo systemctl restart caddy`
4. Done.
