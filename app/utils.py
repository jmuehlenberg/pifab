import json, os, tempfile, re
from pathlib import Path

def load_json(path: Path) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}
    except UnicodeDecodeError:
        with open(path, "r", encoding="utf-8-sig") as f:
            return json.load(f)

def atomic_save_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.chmod(tmp, 0o660)
        os.replace(tmp, path)
        os.chmod(path, 0o660)
    except Exception:
        raise

def normalize_uid(raw: str) -> str:
    if raw is None: return ""
    return re.sub(r"[^0-9a-fA-F]", "", raw).upper()

def coerce_device_entry(v):
    if isinstance(v, dict):
        return {"label": (v.get("label") or ""), "ip": (v.get("ip") or "")}
    if isinstance(v, str):
        return {"label": v, "ip": ""}
    return {"label": "", "ip": ""}

def sort_key(dev_key: str):
    s = str(dev_key)
    return (0, int(s), "") if s.isdigit() else (1, None, s.lower())
