import asyncio, time
from flask import Blueprint, jsonify, request, current_app as app
try:
    import httpx
except ImportError:
    httpx = None
from ..utils import load_json, coerce_device_entry

bp = Blueprint("api_mystrom", __name__)
REQ_TO = 0.8
POLL_ALL_TO = 2.5

def _devices_with_ip():
    raw = load_json(app.config["DEVICES_FILE"])
    devices=[]; seen=set()
    for key, val in raw.items():
        entry=coerce_device_entry(val)
        ip=(entry.get("ip") or "").strip()
        if not ip or ip in seen: continue
        seen.add(ip)
        name=(entry.get("label") or "").strip() or f"Device {key}"
        devices.append({"id":str(key),"name":name,"ip":ip})
    return devices

async def _fetch_one(client, d):
    ip=d["ip"]; base=f"http://{ip}"
    res={"id":d["id"],"name":d["name"],"ip":ip,"ok":False,"relay":None,"power":None,
         "temp_measured":None,"temp_compensated":None,"latency_ms":None,"error":None}
    t0=time.perf_counter()
    try:
        r=await client.get(f"{base}/report", timeout=REQ_TO); r.raise_for_status()
        report=r.json()
        temp=None
        try:
            rt=await client.get(f"{base}/temp", timeout=REQ_TO)
            if rt.status_code==200: temp=rt.json()
        except Exception: temp=None
        res["relay"]=bool(report.get("relay"))
        p=report.get("power")
        try: res["power"]=float(p) if p is not None else None
        except Exception: res["power"]=None
        if temp:
            res["temp_measured"]=temp.get("measured")
            res["temp_compensated"]=temp.get("compensated")
        res["ok"]=True
    except Exception as e:
        res["error"]=str(e)
    res["latency_ms"]=round((time.perf_counter()-t0)*1000,1)
    return res

async def _poll_all():
    devs=_devices_with_ip()
    if not devs: return {"timestamp":int(time.time()*1000),"devices":[],"total_power":0.0}
    async with httpx.AsyncClient() as client:
        try:
            rows=await asyncio.wait_for(asyncio.gather(*(_fetch_one(client,d) for d in devs)), timeout=POLL_ALL_TO)
        except asyncio.TimeoutError:
            rows=[]
    total=round(sum((d.get("power") or 0.0) for d in rows if d.get("ok")), 2)
    return {"timestamp":int(time.time()*1000),"devices":rows,"total_power":total}

@bp.get("/mystrom_live")
def api_mystrom_live():
    if httpx is None:
        return jsonify({"error":"httpx not installed","devices":[]}), 500
    try:
        data=asyncio.run(_poll_all())
    except RuntimeError:
        loop=asyncio.new_event_loop()
        try:
            asyncio.set_event_loop(loop)
            data=loop.run_until_complete(_poll_all())
        finally:
            loop.close()
    return jsonify(data)

@bp.post("/mystrom_relay")
def api_mystrom_relay():
    if httpx is None:
        return jsonify({"ok":False,"error":"httpx not installed"}), 500
    dev_id=(request.values.get("id") or "").strip()
    state_raw=(request.values.get("state") or "0").strip().lower()
    state=1 if state_raw in ("1","on","true","an") else 0
    if not dev_id: return jsonify({"ok":False,"error":"missing id"}),400

    users=load_json(app.config["USERS_FILE"])
    sess = load_json(app.config["SESSIONS_FILE"])
    active=(sess.get("active") or {})
    allowed=False
    for uid in active.keys():
        u=users.get(uid) or {}
        if str((u.get("devices") or {}).get(str(dev_id),0))=="1":
            allowed=True; break
    if not allowed:
        return jsonify({"ok":False,"error":"no_active_authorized_user"}), 403

    raw = load_json(app.config["DEVICES_FILE"])
    entry=raw.get(str(dev_id)); ip=""
    if isinstance(entry, dict): ip=(entry.get("ip") or "").strip()
    if not ip: return jsonify({"ok":False,"error":"device_ip_missing"}),400

    url=f"http://{ip}/relay?state={1 if state==1 else 0}"
    try:
        r=httpx.get(url, timeout=1.2); r.raise_for_status()
        try: relay=bool(r.json().get("relay"))
        except Exception: relay=(state==1)
        return jsonify({"ok":True,"id":str(dev_id),"ip":ip,"relay":relay})
    except Exception as e:
        return jsonify({"ok":False,"id":str(dev_id),"ip":ip,"error":str(e)}), 502
