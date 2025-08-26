import os
from pathlib import Path
from flask import Flask

def create_app() -> Flask:
    app = Flask(__name__)
    app.secret_key = os.environ.get("PIFAB_SECRET", "change-me")

    data_dir = Path(os.environ.get("PIFAB_DATA_DIR", "/var/lib/pifab")).resolve()
    log_dir  = Path(os.environ.get("PIFAB_LOG_DIR",  "/var/log/pifab")).resolve()
    app.config.update(
        DATA_DIR=data_dir,
        LOG_DIR=log_dir,
        LAST_UID_FILE=data_dir / "last_uid.json",
        USERS_FILE=data_dir / "users.json",
        DEVICES_FILE=data_dir / "devices.json",
        SESSIONS_FILE=data_dir / "sessions.json",
    )
    data_dir.mkdir(parents=True, exist_ok=True)

    from .api.users    import bp as users_bp
    from .api.devices  import bp as devices_bp
    from .api.last_uid import bp as last_uid_bp
    from .api.sessions import bp as sessions_bp
    from .api.mystrom  import bp as mystrom_bp
    from .views        import bp as views_bp

    app.register_blueprint(users_bp,    url_prefix="/api")
    app.register_blueprint(devices_bp,  url_prefix="/api")
    app.register_blueprint(last_uid_bp, url_prefix="/api")
    app.register_blueprint(sessions_bp, url_prefix="/api")
    app.register_blueprint(mystrom_bp,  url_prefix="/api")
    app.register_blueprint(views_bp)
    return app
