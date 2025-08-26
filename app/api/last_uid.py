from flask import Blueprint, jsonify, current_app as app
from ..utils import load_json

bp = Blueprint("api_last_uid", __name__)

@bp.get("/last_uid")
def api_last_uid():
    p = app.config["LAST_UID_FILE"]
    try:
        d = load_json(p)
        return jsonify({
            "uid": str(d.get("uid","") or ""),
            "ts": int(d.get("ts",0) or 0),
            "uid_len": int(d.get("uid_len",0) or 0),
            "ok": True, "exists": True
        })
    except Exception as e:
        return jsonify({"uid":"", "ts":0, "uid_len":0, "ok":False, "exists": p.exists(), "error": repr(e)})
