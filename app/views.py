from flask import Blueprint, render_template, current_app as app
from .utils import load_json

bp = Blueprint("views", __name__, template_folder="templates", static_folder="static")

@bp.get("/")
def home():
    last_uid = ""
    try:
        d = load_json(app.config["LAST_UID_FILE"])
        last_uid = d.get("uid", "") or ""
    except Exception:
        pass
    return render_template("home.html", last_uid_val=last_uid)

@bp.get("/settings")
def settings():
    users   = load_json(app.config["USERS_FILE"])
    devices = load_json(app.config["DEVICES_FILE"])
    return render_template("settings.html", users=users, devices=devices)

@bp.get("/control")
@bp.get("/fablab-control")
@bp.get("/fablab-control.html")
def control():
    return render_template("fablab-control.html")
