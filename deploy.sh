#!/bin/bash

# Habit Tracker Deployment Script for Linux/Armbian
# Run this script as root or with sudo

set -e

APP_NAME="habit-tracker"
APP_DIR="/var/www/${APP_NAME}"
SERVICE_NAME="${APP_NAME}"
USER="www-data"
PORT="5000"

echo "==================================="
echo "Habit Tracker Deployment Script"
echo "==================================="
echo ""

# Check if running as root
if [ "$EUID" -ne 0 ]; then 
    echo "❌ Please run as root or with sudo"
    exit 1
fi

# Update system
echo "📦 Updating system packages..."
apt update
apt install -y python3 python3-pip python3-venv nginx

# Create app directory
echo "📁 Creating application directory..."
mkdir -p ${APP_DIR}

# Check if files exist
if [ ! -f "app.py" ]; then
    echo "❌ app.py not found in current directory!"
    echo "Please run this script from the habit-tracker directory."
    exit 1
fi

# Copy files
echo "📂 Copying application files..."
cp -r . ${APP_DIR}/

# Set permissions
echo "🔐 Setting permissions..."
chown -R ${USER}:${USER} ${APP_DIR}
chmod -R 755 ${APP_DIR}

# Create virtual environment
echo "🐍 Creating Python virtual environment..."
cd ${APP_DIR}
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# Generate secret key
SECRET_KEY=$(python3 -c "import secrets; print(secrets.token_hex(32))")

# Create systemd service file
echo "⚙️ Creating systemd service..."
cat > /etc/systemd/system/${SERVICE_NAME}.service << EOF
[Unit]
Description=Habit Tracker Flask App
After=network.target

[Service]
User=${USER}
Group=${USER}
WorkingDirectory=${APP_DIR}
Environment="PATH=${APP_DIR}/venv/bin"
Environment="SECRET_KEY=${SECRET_KEY}"
ExecStart=${APP_DIR}/venv/bin/gunicorn -w 4 -b 127.0.0.1:${PORT} app:app
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

# Create nginx config
echo "🌐 Configuring Nginx..."
cat > /etc/nginx/sites-available/${APP_NAME} << EOF
server {
    listen 80;
    server_name _;  # Accept any hostname

    client_max_body_size 10M;

    location / {
        proxy_pass http://127.0.0.1:${PORT};
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_connect_timeout 60s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;
    }

    location /static {
        alias ${APP_DIR}/static;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }

    # Security headers
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-XSS-Protection "1; mode=block" always;
}
EOF

# Enable nginx site
ln -sf /etc/nginx/sites-available/${APP_NAME} /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default

# Test nginx config
nginx -t

# Start services
echo "🚀 Starting services..."
systemctl daemon-reload
systemctl enable ${SERVICE_NAME}
systemctl start ${SERVICE_NAME}
systemctl enable nginx
systemctl restart nginx

# Wait for service to start
sleep 2

# Check status
echo ""
echo "==================================="
echo "✅ Deployment Complete!"
echo "==================================="
echo ""
echo "Service Status:"
systemctl is-active ${SERVICE_NAME} && echo "✅ ${SERVICE_NAME} is running" || echo "❌ ${SERVICE_NAME} failed to start"
systemctl is-active nginx && echo "✅ Nginx is running" || echo "❌ Nginx failed to start"
echo ""
echo "Your Habit Tracker is now available at:"
echo "  • http://localhost"
echo "  • http://$(hostname -I | awk '{print $1}')"
echo ""
echo "To check logs:"
echo "  sudo journalctl -u ${SERVICE_NAME} -f"
echo ""
echo "To restart:"
echo "  sudo systemctl restart ${SERVICE_NAME}"
echo ""
