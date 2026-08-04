#!/bin/bash
# ============================================================
# VPS SETUP SCRIPT — smccabe-marketing.com
# Run as root on fresh Ubuntu Server
# ============================================================

set -e

# --- Configuration ---
DOMAIN="smccabe-marketing.com"
USERNAME="sean"
EMAIL="seanmccabedesign@gmail.com"
GITHUB_USER="seanmccabe"  # Change if different

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${GREEN}Starting VPS setup for ${DOMAIN}...${NC}"

# --- 1. System Update ---
echo -e "${GREEN}[1/10] Updating system packages...${NC}"
apt update && apt upgrade -y

# --- 2. Create non-root user ---
echo -e "${GREEN}[2/10] Creating user '${USERNAME}'...${NC}"
if ! id "$USERNAME" &>/dev/null; then
    adduser --gecos "" --disabled-password "$USERNAME"
    echo "${USERNAME}:$(openssl rand -base64 24)" | chpasswd
    usermod -aG sudo "$USERNAME"
    # Copy SSH keys from root
    mkdir -p /home/$USERNAME/.ssh
    cp /root/.ssh/authorized_keys /home/$USERNAME/.ssh/ 2>/dev/null || true
    chown -R $USERNAME:$USERNAME /home/$USERNAME/.ssh
    chmod 700 /home/$USERNAME/.ssh
    chmod 600 /home/$USERNAME/.ssh/authorized_keys 2>/dev/null || true
    # Allow sudo without password for setup
    echo "$USERNAME ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/$USERNAME
    echo -e "${YELLOW}  User '$USERNAME' created. SSH keys copied from root.${NC}"
else
    echo -e "${YELLOW}  User '$USERNAME' already exists, skipping.${NC}"
fi

# --- 3. Install essential packages ---
echo -e "${GREEN}[3/10] Installing essentials...${NC}"
apt install -y \
    curl wget git vim htop ufw fail2ban \
    ca-certificates gnupg lsb-release \
    apt-transport-https software-properties-common \
    build-essential unzip jq

# --- 4. Install Docker ---
echo -e "${GREEN}[4/10] Installing Docker...${NC}"
if ! command -v docker &>/dev/null; then
    curl -fsSL https://get.docker.com | sh
    usermod -aG docker $USERNAME
    systemctl enable docker
    systemctl start docker
    echo -e "${YELLOW}  Docker installed.${NC}"
else
    echo -e "${YELLOW}  Docker already installed, skipping.${NC}"
fi

# Install Docker Compose plugin
echo -e "${GREEN}  Installing Docker Compose...${NC}"
apt install -y docker-compose-plugin 2>/dev/null || true

# --- 5. Install Caddy ---
echo -e "${GREEN}[5/10] Installing Caddy...${NC}"
if ! command -v caddy &>/dev/null; then
    apt install -y debian-keyring debian-archive-keyring
    curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
    curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' | tee /etc/apt/sources.list.d/caddy-stable.list
    apt update
    apt install -y caddy
    echo -e "${YELLOW}  Caddy installed.${NC}"
else
    echo -e "${YELLOW}  Caddy already installed, skipping.${NC}"
fi

# --- 6. Firewall ---
echo -e "${GREEN}[6/10] Configuring firewall...${NC}"
ufw default deny incoming
ufw default allow outgoing
ufw allow OpenSSH
ufw allow http
ufw allow https
ufw --force enable
echo -e "${YELLOW}  Firewall enabled (SSH, HTTP, HTTPS).${NC}"

# --- 7. Fail2ban ---
echo -e "${GREEN}[7/10] Configuring fail2ban...${NC}"
systemctl enable fail2ban
systemctl start fail2ban

# --- 8. Create project structure ---
echo -e "${GREEN}[8/10] Creating project directories...${NC}"
mkdir -p /home/$USERNAME/projects
mkdir -p /home/$USERNAME/docker
mkdir -p /var/www/$DOMAIN

# Subdomain directories
for sub in synth dash media lab dev iot; do
    mkdir -p /var/www/${sub}.${DOMAIN}
    # Create placeholder index for each subdomain
    cat > /var/www/${sub}.${DOMAIN}/index.html << PLACEHOLDER
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>${sub}.${DOMAIN}</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
            background: #1a1a2e;
            color: #e0c097;
            font-family: 'Courier New', monospace;
        }
        .container {
            text-align: center;
            padding: 2rem;
        }
        h1 {
            font-size: 2.5rem;
            margin-bottom: 1rem;
            color: #d4a574;
            text-shadow: 0 0 20px rgba(212, 165, 116, 0.3);
        }
        p { font-size: 1.1rem; opacity: 0.7; }
        .badge {
            display: inline-block;
            margin-top: 1.5rem;
            padding: 0.5rem 1.5rem;
            border: 1px solid #d4a574;
            border-radius: 2rem;
            font-size: 0.85rem;
            text-transform: uppercase;
            letter-spacing: 0.15em;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>${sub^^}</h1>
        <p>Coming soon to ${sub}.${DOMAIN}</p>
        <span class="badge">Under Construction</span>
    </div>
</body>
</html>
PLACEHOLDER
done

# Main site placeholder
cat > /var/www/$DOMAIN/index.html << 'MAINPAGE'
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Sean McCabe — Portfolio</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
            background: #0d1117;
            color: #e0c097;
            font-family: 'Courier New', monospace;
        }
        .container { text-align: center; padding: 2rem; }
        h1 {
            font-size: 3rem;
            margin-bottom: 1rem;
            background: linear-gradient(135deg, #d4a574, #c17f4e);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }
        p { font-size: 1.2rem; opacity: 0.6; margin-bottom: 2rem; }
        .status {
            display: inline-block;
            padding: 0.5rem 2rem;
            border: 1px solid #d4a574;
            border-radius: 2rem;
            animation: pulse 2s infinite;
        }
        @keyframes pulse {
            0%, 100% { opacity: 1; }
            50% { opacity: 0.5; }
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>SEAN McCABE</h1>
        <p>Portfolio loading...</p>
        <span class="status">Initializing 3D Environment</span>
    </div>
</body>
</html>
MAINPAGE

chown -R $USERNAME:$USERNAME /home/$USERNAME/projects
chown -R $USERNAME:$USERNAME /home/$USERNAME/docker
chown -R $USERNAME:$USERNAME /var/www/

# --- 9. Configure Caddy ---
echo -e "${GREEN}[9/10] Configuring Caddy reverse proxy...${NC}"
cat > /etc/caddy/Caddyfile << CADDYFILE
# ============================================================
# Caddy Reverse Proxy — smccabe-marketing.com
# ============================================================

# Main portfolio site
${DOMAIN} {
    root * /var/www/${DOMAIN}
    encode gzip
    file_server

    header {
        X-Frame-Options "SAMEORIGIN"
        X-Content-Type-Options "nosniff"
        X-XSS-Protection "1; mode=block"
        Referrer-Policy "strict-origin-when-cross-origin"
    }

    # SPA fallback
    @notStatic {
        not path /static/* /images/* /css/* /js/* *.ico *.png *.jpg *.jpeg *.gif *.svg *.woff *.woff2 *.js *.css
    }
    handle @notStatic {
        try_files {path} /index.html
    }
}

# www redirect
www.${DOMAIN} {
    redir https://${DOMAIN}{uri} permanent
}

# Synth app — reverse proxy to Docker container
synth.${DOMAIN} {
    reverse_proxy localhost:3001
    encode gzip
}

# Dashboard / IoT hub
dash.${DOMAIN} {
    reverse_proxy localhost:3002
    encode gzip
}

# Media library
media.${DOMAIN} {
    reverse_proxy localhost:3003
    encode gzip
}

# Lab / experiments
lab.${DOMAIN} {
    reverse_proxy localhost:3004
    encode gzip
}

# Dev — staging / development builds
dev.${DOMAIN} {
    reverse_proxy localhost:3005
    encode gzip
}

# IoT hub (separate from main dashboard if needed)
iot.${DOMAIN} {
    reverse_proxy localhost:3006
    encode gzip
}
CADDYFILE

systemctl restart caddy
echo -e "${YELLOW}  Caddy configured with subdomain routing.${NC}"

# --- 10. Generate SSH key for GitHub ---
echo -e "${GREEN}[10/10] Generating SSH key for GitHub...${NC}"
su - $USERNAME -c "ssh-keygen -t ed25519 -C '$EMAIL' -f ~/.ssh/id_ed25519 -N ''"

# --- Done ---
echo ""
echo -e "${GREEN}============================================================${NC}"
echo -e "${GREEN}  SETUP COMPLETE!${NC}"
echo -e "${GREEN}============================================================${NC}"
echo ""
echo -e "${YELLOW}Your server is ready. Here's what you need to do next:${NC}"
echo ""
echo -e "1. ${GREEN}Add this SSH key to GitHub:${NC}"
su - $USERNAME -c "cat ~/.ssh/id_ed25519.pub"
echo ""
echo -e "2. ${GREEN}Point your DNS records:${NC}"
echo "   A record:  ${DOMAIN}         → YOUR_VPS_IP"
echo "   A record:  *.${DOMAIN}       → YOUR_VPS_IP"
echo "   (The wildcard covers all subdomains)"
echo ""
echo -e "3. ${GREEN}SSH in as your new user:${NC}"
echo "   ssh ${USERNAME}@YOUR_VPS_IP"
echo ""
echo -e "4. ${GREEN}Your web roots:${NC}"
echo "   Main:   /var/www/${DOMAIN}/"
echo "   Synth:  Docker → localhost:3001"
echo "   Dash:   Docker → localhost:3002"
echo "   Media:  Docker → localhost:3003"
echo "   Lab:    Docker → localhost:3004"
echo ""
echo -e "${GREEN}============================================================${NC}"
