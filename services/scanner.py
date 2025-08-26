#!/usr/bin/env python3
import os, json, time, tempfile
from pathlib import Path

import board, busio
from adafruit_pn532.i2c import PN532_I2C

LAST_UID_FILE = Path(os.environ.get("LAST_UID_FILE", "/var/lib/pifab/last_uid.json"))

def atomic_write_json(path: Path, data: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=path.name + ".", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2); f.write("\n")
    os.chmod(tmp, 0o660)
    os.replace(tmp, path); os.chmod(path, 0o660)

def main():
    i2c = busio.I2C(board.SCL, board.SDA)
    pn = PN532_I2C(i2c, debug=False)
    ic, ver, rev, support = pn.firmware_version
    print(f"[scanner] PN532 Firmware {ver}.{rev} (IC={ic}, support=0x{support:02X})")
    pn.SAM_configuration()
    print("[scanner] ready. hold a tag to the reader…")
    last = b""
    while True:
        uid = pn.read_passive_target(timeout=0.5)
        if uid:
            if uid != last:
                last = uid
                payload = {"uid": uid.hex().upper(), "uid_len": len(uid), "ts": int(time.time())}
                atomic_write_json(LAST_UID_FILE, payload)
                print(f"[scanner] seen {payload['uid']}")
            time.sleep(0.8)
        else:
            time.sleep(0.1)

if __name__ == "__main__":
    main()
