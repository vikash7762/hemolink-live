import hashlib, hmac, os, time
from typing import Literal
from bson import ObjectId
from fastapi import FastAPI, Header, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from app import database as db

SECRET = os.environ["SECRET_KEY"].encode()
HOSPITAL_PASSWORD = os.environ["HOSPITAL_PASSWORD"]
Group = Literal["O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"]
# Red cell compatibility: patient group -> donor groups
CAN_RECEIVE = {
    "O-": ["O-"], "O+": ["O-", "O+"], "A-": ["O-", "A-"], "A+": ["O-", "O+", "A-", "A+"],
    "B-": ["O-", "B-"], "B+": ["O-", "O+", "B-", "B+"], "AB-": ["O-", "A-", "B-", "AB-"],
    "AB+": ["O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"],
}
app = FastAPI(title="HemoLink")
app.mount("/static", StaticFiles(directory="frontend"), name="static")
online: dict[str, WebSocket] = {}

def make_token(who: str, hours: int) -> str:
    body = f"{who}.{int(time.time()) + hours * 3600}"
    return body + "." + hmac.new(SECRET, body.encode(), hashlib.sha256).hexdigest()

def read_token(token: str) -> str:
    try:
        who, exp, sig = token.split(".")
        good = hmac.new(SECRET, f"{who}.{exp}".encode(), hashlib.sha256).hexdigest()
        if hmac.compare_digest(sig, good) and int(exp) > time.time():
            return who
    except (ValueError, TypeError):
        pass
    raise HTTPException(401, "Please sign in again")

class Point(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    def geo(self):
        return {"type": "Point", "coordinates": [self.lng, self.lat]}

class Donor(Point):
    name: str = Field(min_length=2, max_length=60)
    phone: str = Field(pattern=r"^\+?\d{10,13}$")
    blood_group: Group

class SOS(Point):
    blood_group: Group

class Share(Point):
    request_id: str

class Login(BaseModel):
    password: str

async def send(who: str, data: dict):
    ws = online.get(who)
    if ws:
        try:
            await ws.send_json(data)
        except Exception:
            online.pop(who, None)

@app.on_event("startup")
async def indexes():
    await db.users.create_index([("location", "2dsphere")])

@app.get("/")
def donor_page():
    return FileResponse("frontend/index.html")

@app.get("/hospital")
def hospital_page():
    return FileResponse("frontend/hospital.html")

@app.post("/register")
async def register(d: Donor):
    if await db.users.find_one({"phone": d.phone}):
        raise HTTPException(409, "This phone number is already registered")
    r = await db.users.insert_one({"name": d.name, "phone": d.phone, "blood_group": d.blood_group, "location": d.geo(), "is_active": True})
    return {"token": make_token(str(r.inserted_id), 24 * 30)}

@app.post("/hospital/login")
def login(body: Login):
    if not hmac.compare_digest(body.password.encode(), HOSPITAL_PASSWORD.encode()):
        time.sleep(1)
        raise HTTPException(401, "Wrong password")
    return {"token": make_token("hospital", 8)}

@app.post("/request-blood")
async def sos(s: SOS, authorization: str = Header("")):
    if read_token(authorization.removeprefix("Bearer ")) != "hospital":
        raise HTTPException(403, "Hospital sign-in required")
    donors = await db.users.find({
        "blood_group": {"$in": CAN_RECEIVE[s.blood_group]}, "is_active": True,
        "location": {"$near": {"$geometry": s.geo(), "$maxDistance": 5000}},
    }).to_list(100)
    ids = [str(d["_id"]) for d in donors]
    r = await db.requests.insert_one({"blood_group": s.blood_group, "location": s.geo(), "notified": ids, "created": time.time()})
    for i in ids:
        await send(i, {"event": "sos", "request_id": str(r.inserted_id), "blood_group": s.blood_group, "lat": s.lat, "lng": s.lng})
    return {"matched": len(ids), "online": sum(i in online for i in ids)}

@app.post("/share-location")
async def share(s: Share, authorization: str = Header("")):
    who = read_token(authorization.removeprefix("Bearer "))
    if not ObjectId.is_valid(s.request_id):
        raise HTTPException(404, "Request not found")
    req = await db.requests.find_one({"_id": ObjectId(s.request_id)})
    if not req or who not in req["notified"] or time.time() - req["created"] > 7200:
        raise HTTPException(403, "This request is not open for you")
    donor = await db.users.find_one({"_id": ObjectId(who)})
    await send("hospital", {"event": "donor", "id": who, "name": donor["name"], "phone": donor["phone"], "group": donor["blood_group"], "lat": s.lat, "lng": s.lng})
    return {"ok": True}

@app.websocket("/ws")
async def ws(socket: WebSocket):
    await socket.accept()
    try:
        who = read_token(await socket.receive_text())  # token is the first message
        online[who] = socket
        while True:
            await socket.receive_text()
    except HTTPException:
        await socket.close(code=4401)
    except WebSocketDisconnect:
        for k, v in list(online.items()):
            if v is socket:
                del online[k]
