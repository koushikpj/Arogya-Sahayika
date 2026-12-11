"""Arogya Sahayika - simple offline-first ASHA companion (FastAPI + SQLite)."""
import csv, io, sqlite3, time
from pathlib import Path
import jwt
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles

SECRET = "change-me-in-production"
DB = Path(__file__).parent / "arogya.db"
DEMO_OTP = "1234"  # replace with an SMS provider in production
USERS = {"9999999999": ("Asha Devi", "ASHA"), "8888888888": ("Supervisor Rao", "SUPERVISOR")}

COLS = {
    "patients": ["name", "age", "gender", "village", "phone", "pregnant", "edd", "bp_sys", "bp_dia", "hb", "risk"],
    "visits": ["patient_id", "notes", "bp_sys", "bp_dia", "hb", "lat", "lng", "visited_at", "worker"],
    "tasks": ["title", "status", "due_date", "patient_id"],
    "inventory": ["medicine", "stock", "expiry"],
}

def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c

def init():
    c = db()
    for t, cols in COLS.items():
        c.execute(f"CREATE TABLE IF NOT EXISTS {t} (id TEXT PRIMARY KEY, {','.join(cols)}, "
                  "updated_at REAL, server_ts REAL, deleted INTEGER DEFAULT 0)")
    c.commit(); c.close()

def risk(d):
    """Simple rule-based pregnancy risk. Decision support only, not a diagnosis."""
    if not d.get("pregnant"):
        return "none"
    age, sys_, dia, hb = d.get("age"), d.get("bp_sys"), d.get("bp_dia"), d.get("hb")
    if (age is not None and (age < 18 or age > 35)) or (sys_ and sys_ >= 140) or (dia and dia >= 90) or (hb is not None and hb < 7):
        return "high"
    return "normal"

app = FastAPI(title="Arogya Sahayika API")
init()

def user(authorization: str = Header("")):
    try:
        return jwt.decode(authorization.removeprefix("Bearer "), SECRET, algorithms=["HS256"])
    except Exception:
        raise HTTPException(401, "Invalid or expired token")

@app.post("/api/login")
def login(body: dict):
    phone, otp = str(body.get("phone", "")), str(body.get("otp", ""))
    if phone not in USERS or otp != DEMO_OTP:
        raise HTTPException(401, "Wrong phone number or OTP")
    name, role = USERS[phone]
    token = jwt.encode({"sub": phone, "name": name, "role": role, "exp": int(time.time()) + 7 * 86400}, SECRET, "HS256")
    return {"token": token, "name": name, "role": role}

@app.post("/api/sync/push")
def push(items: list[dict], u=Depends(user)):
    """Idempotent: re-sending the same item is safe. Newer updated_at wins (last-write-wins)."""
    c, applied = db(), 0
    for it in items:
        ent = it.get("entity")
        if ent not in COLS:
            continue
        cols, data, ts = COLS[ent], dict(it.get("data", {})), it.get("updated_at", time.time())
        if ent == "patients":
            data["risk"] = risk(data)
        old = c.execute(f"SELECT updated_at FROM {ent} WHERE id=?", (it["id"],)).fetchone()
        if old and old["updated_at"] > ts:
            continue
        c.execute(
            f"INSERT INTO {ent} (id,{','.join(cols)},updated_at,server_ts,deleted) VALUES ({','.join('?' * (len(cols) + 4))}) "
            f"ON CONFLICT(id) DO UPDATE SET {','.join(f'{k}=excluded.{k}' for k in cols)},"
            "updated_at=excluded.updated_at,server_ts=excluded.server_ts,deleted=excluded.deleted",
            [it["id"], *[data.get(k) for k in cols], ts, time.time(), int(it.get("deleted", 0))])
        applied += 1
    c.commit(); c.close()
    return {"applied": applied}

@app.get("/api/sync/pull")
def pull(since: float = 0, u=Depends(user)):
    c, now = db(), time.time()
    changes = {t: [dict(r) for r in c.execute(f"SELECT * FROM {t} WHERE server_ts>?", (since,))] for t in COLS}
    c.close()
    return {"changes": changes, "server_time": now}

@app.get("/api/export/patients.csv")
def export(u=Depends(user)):
    if u["role"] != "SUPERVISOR":
        raise HTTPException(403, "Supervisors only")
    c = db()
    rows = c.execute("SELECT id," + ",".join(COLS["patients"]) + " FROM patients WHERE deleted=0").fetchall()
    c.close()
    buf = io.StringIO(); w = csv.writer(buf)
    w.writerow(["id", *COLS["patients"]]); w.writerows([list(r) for r in rows]); buf.seek(0)
    return StreamingResponse(buf, media_type="text/csv", headers={"Content-Disposition": "attachment; filename=patients.csv"})

app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True))
