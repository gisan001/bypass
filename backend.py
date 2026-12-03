import os
import sys
import threading
import subprocess
import requests
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UID_RAW_URL = "https://raw.githubusercontent.com/gisan001/bypass/refs/heads/main/uid.txt"
FIREBASE_URL = "https://axc-corp-default-rtdb.asia-southeast1.firebasedatabase.app/users.json"

WHITELISTED_UIDS = set()

def load_whitelist():
    global WHITELISTED_UIDS
    new_uids = set()
    
    # 1. GitHub Raw
    try:
        resp = requests.get(UID_RAW_URL, timeout=10)
        if resp.status_code == 200:
            for line in resp.text.split("\n"):
                line = line.strip()
                if line and line.isdigit():
                    new_uids.add(line)
    except Exception as e:
        print(f"[!] GitHub fetch error: {e}")

    # 2. Firebase
    try:
        resp = requests.get(FIREBASE_URL, timeout=10)
        if resp.status_code == 200:
            users = resp.json()
            if users:
                for user_data in users.values():
                    uids = user_data.get("uids", {})
                    if isinstance(uids, dict):
                        for uid_data in uids.values():
                            if isinstance(uid_data, dict) and "uid" in uid_data:
                                new_uids.add(str(uid_data["uid"]))
    except Exception as e:
        print(f"[!] Firebase error: {e}")

    WHITELISTED_UIDS = new_uids
    print(f"[✓] Loaded {len(WHITELISTED_UIDS)} UIDs")

load_whitelist()

class UIDRequest(BaseModel):
    uid: str
    admin_key: str

@app.get("/api/status")
async def get_status():
    return {"status": "online", "uids": list(WHITELISTED_UIDS)}

@app.post("/api/add_uid")
async def add_uid(req: UIDRequest):
    if req.admin_key != "admin123": # Change this!
        raise HTTPException(status_code=403, detail="Unauthorized")
    WHITELISTED_UIDS.add(req.uid.strip())
    return {"status": "success", "message": f"UID {req.uid} added locally."}

@app.get("/api/check_uid/{uid}")
async def check_uid(uid: str):
    if uid in WHITELISTED_UIDS:
        return {"status": "GRANTED"}
    return {"status": "DENIED"}

def run_proxy():
    print("[PROXY] Starting mitmproxy on 0.0.0.0:9944...")
    subprocess.run([sys.executable, "axcanmol.py"])

if __name__ == "__main__":
    proxy_thread = threading.Thread(target=run_proxy, daemon=True)
    proxy_thread.start()
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
