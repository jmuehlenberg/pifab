from flask import Blueprint, jsonify, current_app as app
from ..utils import load_json

bp = Blueprint("api_users", __name__)

@bp.get("/users")
def api_users():
    return jsonify(load_json(app.config["USERS_FILE"]))
