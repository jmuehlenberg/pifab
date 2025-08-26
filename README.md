# PiFab

Modulare Flask-App für NFC-basierte Zugangskontrolle, myStrom-Integration und einfache Admin-UI.

## Schnellstart (lokal)
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
# WSGI entry:
# from app.main import create_app; application = create_app()
```

## Deploy (Raspberry Pi)
Per Git-Push auf das Bare-Repo am Pi. Der post-receive Hook legt ein Release unter /opt/pifab/releases/<commit> an und setzt /opt/pifab/current.
