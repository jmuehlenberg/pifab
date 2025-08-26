import time
from flask import Blueprint, jsonify, request, current_app as app
from ..utils import load_json, atomic_save_json, normalize_uid

bp = Blueprint("api_sessions", __name__)

def _file(): return app.config["SESSIONS_FILE"]
def _load():
    d = load_json(_file())
    if not isinstance(d, dict): d = {}
    d.setdefault("active", {}); d.setdefault("history", [])
    return d
def _save(d): atomic_save_json(_file(), d)

@bp.route("/punch", methods=["POST","GET"])
def api_punch():
    raw = request.values.get("uid")
    if not raw and request.is_json:
        raw = (request.get_json(silent=True) or {}).get("uid","")
    uid = normalize_uid(raw)
    if not uid:
        return jsonify({"ok":False,"error":"missing uid"}), 400

    users = load_json(app.config["USERS_FILE"])
    uname = (users.get(uid) or {}).get("name", uid)

    sess = _load()
    now = int(time.time())

    if uid in sess["active"]:
        start = int(sess["active"][uid].get("start", now))
        for rec in reversed(sess["history"]):
            if rec.get("uid")==uid and rec.get("end") is None:
                rec["end"] = now; break
        else:
            sess["history"].append({"uid":uid,"name":uname,"start":start,"end":now})
        sess["active"].pop(uid, None)
        _save(sess)
        return jsonify({"ok":True,"status":"clocked_out","uid":uid,"name":uname,"start":start,"end":now})
    else:
        sess["active"][uid] = {"start": now}
        sess["history"].append({"uid":uid,"name":uname,"start":now,"end":None})
        _save(sess)
        return jsonify({"ok":True,"status":"clocked_in","uid":uid,"name":uname,"start":now})

@bp.get("/active_sessions")
def api_active():
    users = load_json(app.config["USERS_FILE"])
    sess  = _load()
    out=[]
    for uid, rec in (sess.get("active") or {}).items():
        u = users.get(uid) or {}
        out.append({"uid": uid, "name": u.get("name", uid), "email": u.get("email",""), "start": int(rec.get("start",0))})
    out.sort(key=lambda r: r["start"], reverse=True)
    return jsonify({"active": out})

@bp.route("/logout", methods=["POST","GET"])
def api_logout():
    raw = request.values.get("uid")
    if not raw and request.is_json:
        raw = (request.get_json(silent=True) or {}).get("uid","")
    uid = normalize_uid(raw)
    if not uid:
        return jsonify({"ok":False,"error":"missing uid"}), 400
    users = load_json(app.config["USERS_FILE"])
    uname = (users.get(uid) or {}).get("name", uid)
    sess = _load(); now=int(time.time())
    if uid not in sess["active"]):
        return jsonify({"ok":True,"status":"already_logged_out","uid":uid,"name":uname})
    start=int(sess["active"][uid].get("start", now))
    for rec in reversed(sess["history"]):
        if rec.get("uid")==uid and rec.get("end") is None:
            rec["end"]=now; break
    else:
        sess["history"].append({"uid":uid,"name":uname,"start":start,"end":now})
    sess["active"].pop(uid, None)
    _save(sess)
    return jsonify({"ok":True,"status":"clocked_out","uid":uid,"name":uname,"start":start,"end":now})

@bp.post("/logout_all")
def api_logout_all():
    sess=_load(); now=int(time.time()); users=load_json(app.config["USERS_FILE"])
    count=0
    for uid, rec in list(sess["active"].items()):
        start=int(rec.get("start",now)); uname=(users.get(uid) or {}).get("name",uid)
        for h in reversed(sess["history"]):
            if h.get("uid")==uid and h.get("end") is None:
                h["end"]=now; break
        else:
            sess["history"].append({"uid":uid,"name":uname,"start":start,"end":now})
        count+=1
    sess["active"].clear()
    _save(sess)
    return jsonify({"ok":True,"status":"all_clocked_out","count":count})
