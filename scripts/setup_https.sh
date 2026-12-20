#!/usr/bin/env bash
# One-time HTTPS setup on the server. The system nginx answers on ports 80/443 for the
# domain and passes everything to the Docker backend on 127.0.0.1:<port>. Certbot gets a
# free Let's Encrypt certificate and renews it by itself (certbot.timer).
# Certbot asks for your e-mail and for agreement to the Let's Encrypt terms.
#
# Usage (on the server, in the project folder):
#   sudo scripts/setup_https.sh api.example.uz [backend port, default 8800]
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
    echo "Run with sudo: sudo $0 <domain> [port]" >&2
    exit 1
fi
DOMAIN="${1:?Usage: sudo $0 <domain> [backend port]}"
BACKEND_PORT="${2:-8800}"
SITE_FILE="/etc/nginx/sites-available/myschool-api"

apt-get install -y nginx certbot python3-certbot-nginx

# Plain HTTP site first; certbot adds the HTTPS part and the http -> https redirect.
cat > "$SITE_FILE" <<EOF
server {
    listen 80;
    listen [::]:80;
    server_name $DOMAIN;
    client_max_body_size 1m;

    location / {
        proxy_pass http://127.0.0.1:$BACKEND_PORT;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        # Stream audio/video straight through instead of buffering whole files on disk.
        proxy_buffering off;
        proxy_read_timeout 60s;
    }
}
EOF
ln -sf "$SITE_FILE" /etc/nginx/sites-enabled/myschool-api

nginx -t
systemctl enable --now nginx
systemctl reload nginx

certbot --nginx -d "$DOMAIN" --redirect

echo
echo "HTTPS is ready: https://$DOMAIN/api/v1/health"
