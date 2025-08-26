from flask import Blueprint, jsonify, current_app as app
from ..utils import load_json

bp = Blueprint("api_devices", __name__)

@bp.get("/devices")
def api_devices():
    return jsonify(load_json(app.config["DEVICES_FILE"]))
