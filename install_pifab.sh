#!/usr/bin/env bash
# install_pifab.sh — Installer für PiFab auf Raspberry Pi (Bookworm)
# führt Setup für Apache/mod_wsgi, Git-Push-Deploy, I2C und PN532-Scanner durch.
# AUSFÜHRUNG: sudo bash install_pifab.sh

set -euo pipefail

### --- Konfiguration (bei Bedarf anpassen) ---
APP_USER="pifab"
APP_GROUP="www-data"
BASE="/opt/pifab"
RELEASES="$BASE/releases"
REPO="$BASE/repo.git"
CURRENT="$BASE/current"
VENV="$BASE/venv"

DATA_DIR="/var/lib/pifab"
LOG_DIR="/var/log/pifab"
LAST_UID_FILE="$DATA_DIR/last_uid.json"

VHOST_NAME="pifab.conf"   # /etc/apache2/sites-available/$VHOST_NAME
SERVER_NAME="pifab.local" # optional, rein informativ fürs Log
### -------------------------------------------

if [[ $EUID -ne 0 ]]; then
  echo "Bitte als root ausführen: sudo bash install_pifab.sh"
  exit 1
fi

echo "==> 1) Systempakete installieren/aktualisieren"
apt-get update -y
DEBIAN_FRONTEND=noninteractive apt-get install -y \
  git curl ca-certificates \
  python3 python3-venv python3-pip python3-dev \
  build-essential pkg-config \
  apache2 libapache2-mod-wsgi-py3 \
  i2c-tools python3-smbus

echo "==> 2) I²C aktivieren"
if command -v raspi-config >/dev/null 2>&1; then
  echo "   -> raspi-config gefunden, aktiviere I²C…"
  raspi-config nonint do_i2c 0 || true
else
  echo "   -> raspi-config nicht vorhanden, setze Fallback:"
  # /boot/firmware/config.txt (Bookworm default Pfad)
  BOOTCFG="/boot/firmware/config.txt"
  if [[ -f "$BOOTCFG" ]]; then
    grep -q '^dtparam=i2c_arm=on' "$BOOTCFG" || echo 'dtparam=i2c_arm=on' >> "$BOOTCFG"
  fi
  # i2c-dev beim Boot laden
  grep -q '^i2c-dev' /etc/modules || echo 'i2c-dev' >> /etc/modules
  modprobe i2c-dev || true
fi

echo "==> 3) Systemnutzer & Verzeichnisse"
id -u "$APP_USER" >/dev/null 2>&1 || useradd -r -m -s /usr/sbin/nologin "$APP_USER"
usermod -aG "$APP_GROUP" "$APP_USER" || true
usermod -aG i2c "$APP_USER" || true

mkdir -p "$RELEASES" "$DATA_DIR" "$LOG_DIR"
mkdir -p "$REPO"
chown -R "$APP_USER:$APP_GROUP" "$BASE" "$DATA_DIR" "$LOG_DIR"
chmod 2775 "$BASE" "$DATA_DIR" "$LOG_DIR"

echo "==> 4) Bare Git-Repo + post-receive Hook"
if [[ ! -d "$REPO/refs" ]]; then
  sudo -u "$APP_USER" git init --bare "$REPO"
fi

HOOK="$REPO/hooks/post-receive"
cat > "$HOOK" <<'HOOK'
#!/usr/bin/env bash
set -euo pipefail

APP_USER="pifab"
APP_GROUP="www-data"
BASE="/opt/pifab"
RELEASES="$BASE/releases"
CURRENT="$BASE/current"
VENV="$BASE/venv"

read oldrev newrev refname

# optional: nur main & Tags deployen
case "$refname" in
  refs/heads/main|refs/tags/*) ;;
  *) echo "[post-receive] skip deploy for $refname"; exit 0 ;;
esac

rel="$RELEASES/$newrev"
mkdir -p "$rel"

# Arbeitsbaum auschecken
git --work-tree="$rel" --git-dir="$BASE/repo.git" checkout -f "$newrev"
chown -R "$APP_USER:$APP_GROUP" "$rel"

# venv vorbereiten
if [ ! -d "$VENV" ]; then
  python3 -m venv "$VENV"
fi
source "$VENV/bin/activate"
python -m pip install --upgrade pip wheel >/dev/null 2>&1 || true
if [ -f "$rel/requirements.txt" ]; then
  pip install -r "$rel/requirements.txt"
fi
deactivate

# Symlink current atomar
ln -sfn "$rel" "$CURRENT"
chown -h "$APP_USER:$APP_GROUP" "$CURRENT"

# Apache reload & Scanner neu starten
systemctl reload apache2 || true
systemctl restart pifab-scanner || true

echo "[post-receive] deployed $newrev -> $rel"
HOOK
chmod +x "$HOOK"
chown "$APP_USER:$APP_GROUP" "$HOOK"

echo "==> 5) Python venv vorab anlegen (falls noch nicht vorhanden)"
if [[ ! -d "$VENV" ]]; then
  sudo -u "$APP_USER" python3 -m venv "$VENV"
fi

echo "==> 6) Apache vHost konfigurieren"
VHOST_PATH="/etc/apache2/sites-available/$VHOST_NAME"
cat > "$VHOST_PATH" <<VHOST
<VirtualHost *:80>
    ServerName $SERVER_NAME

    WSGIDaemonProcess pifab python-home=$VENV python-path=$CURRENT
    WSGIScriptAlias / $CURRENT/wsgi.py
    WSGIPassAuthorization On

    <Directory $CURRENT>
        Require all granted
        Options -Indexes +FollowSymLinks
        AllowOverride None
    </Directory>

    Alias /static $CURRENT/app/static
    <Directory $CURRENT/app/static>
        Require all granted
        Options -Indexes
    </Directory>

    ErrorLog  $LOG_DIR/apache-error.log
    CustomLog $LOG_DIR/apache-access.log combined
</VirtualHost>
VHOST

a2enmod wsgi headers >/dev/null
a2dissite 000-default.conf >/dev/null || true
a2ensite "$VHOST_NAME" >/dev/null || true
apache2ctl configtest
systemctl reload apache2

echo "==> 7) PN532 Scanner Service (systemd)"
SERVICE="/etc/systemd/system/pifab-scanner.service"
cat > "$SERVICE" <<UNIT
[Unit]
Description=PiFab PN532 NFC Scanner (writes last_uid.json)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$APP_USER
Group=$APP_GROUP
Environment=LAST_UID_FILE=$LAST_UID_FILE
WorkingDirectory=$CURRENT/services
ExecStart=$VENV/bin/python $CURRENT/services/scanner.py
Restart=always
RestartSec=1

[Install]
WantedBy=multi-user.target
UNIT

systemctl daemon-reload
systemctl enable pifab-scanner >/dev/null

echo "==> 8) Initiale Daten-Dateien"
if [[ ! -f "$LAST_UID_FILE" ]]; then
  echo '{"uid":"","ts":0,"uid_len":0}' > "$LAST_UID_FILE"
fi
chown -R "$APP_USER:$APP_GROUP" "$DATA_DIR"
chmod 660 "$LAST_UID_FILE" || true

echo "==> 9) Zusammenfassung"
echo "   • Git Bare Repo:   $REPO"
echo "   • Arbeitsverz.:    $RELEASES/<commit>, Symlink: $CURRENT"
echo "   • venv:            $VENV"
echo "   • Daten:           $DATA_DIR (last_uid.json, users.json, devices.json, sessions.json)"
echo "   • Logs:            $LOG_DIR"
echo "   • Apache vHost:    $VHOST_PATH"
echo "   • Scanner Service: pifab-scanner (enabled)"

echo
echo "==> 10) Jetzt Code deployen:"
echo "   Auf deinem Entwicklungsrechner im Projektordner:"
echo "     git remote add pi ssh://root@<PI-IP>$REPO"
echo "     git push pi HEAD:refs/heads/main"
echo
echo "Nach dem Push:"
echo "   systemctl status pifab-scanner --no-pager"
echo "   curl -fsS http://127.0.0.1/api/last_uid | python3 -m json.tool || true"
echo
echo "Fertig. ✨"