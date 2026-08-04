"""
deploy-synth.py — uploads synthwave-station-v7.html to synth.smccabe-marketing.com
Run from the "New 3d Website" folder. You'll be prompted for your VPS root password.
"""
import subprocess, sys, os

LOCAL_FILE = r"C:\Users\Filmb\sm-portfolio-site\New 3d Website\synthwave-station-v7.html"
VPS_HOST   = "YOUR_VPS_IP"
VPS_USER   = "root"
VPS_DIR    = "/var/www/synth.smccabe-marketing.com"
VPS_DEST   = f"{VPS_DIR}/index.html"
PSCP       = r"C:\Program Files\PuTTY\pscp.exe"
PLINK      = r"C:\Program Files\PuTTY\plink.exe"

def ask_password():
    import getpass
    return getpass.getpass(f"VPS password for {VPS_USER}@{VPS_HOST}: ")

def run(cmd, password, label):
    print(f"\n→ {label}")
    result = subprocess.run(
        cmd,
        input=password + "\n",
        capture_output=True, text=True
    )
    out = result.stdout + result.stderr
    if out.strip():
        print(out.strip())
    return result.returncode

if not os.path.exists(LOCAL_FILE):
    sys.exit(f"ERROR: Can't find {LOCAL_FILE}")

password = ask_password()

# 1. Make sure the web directory exists on the VPS
rc = run(
    [PLINK, "-batch", "-pw", password, f"{VPS_USER}@{VPS_HOST}",
     f"mkdir -p {VPS_DIR} && echo DIR_OK"],
    password,
    f"Creating {VPS_DIR} on VPS..."
)

# 2. Upload the file via pscp
rc = run(
    [PSCP, "-pw", password, "-batch", LOCAL_FILE, f"{VPS_USER}@{VPS_HOST}:{VPS_DEST}"],
    password,
    "Uploading synthwave-station-v7.html..."
)
if rc != 0:
    sys.exit("Upload failed — check the output above.")

# 3. Confirm Caddy is routing the synth subdomain as a static file server
#    (The placeholder Caddyfile block already points here — just reload to be safe)
rc = run(
    [PLINK, "-batch", "-pw", password, f"{VPS_USER}@{VPS_HOST}",
     "systemctl reload caddy && echo CADDY_OK"],
    password,
    "Reloading Caddy..."
)

print("\n✅ Done! Visit https://synth.smccabe-marketing.com to see it live.")
