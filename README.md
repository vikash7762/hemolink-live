# 🩸 HemoLink: Real-Time Emergency Blood Network

**🚑 Hospital Dashboard:** https://hemolink-live.onrender.com/hospital (sign-in required)
**👤 Donor App:** https://hemolink-live.onrender.com

## 💡 The Problem
In a medical emergency, finding a compatible donor nearby can take hours, and it's hard to know whether a donor is actually coming.

## 🚀 The Solution
1. A signed-in hospital sends an SOS for a blood group.
2. The server finds compatible donors within 5 km (MongoDB 2dsphere).
3. Online donors get a WebSocket alert.
4. When a donor accepts, the hospital sees their location on the map.

## 🔐 Security
Hospital login, signed tokens, input validation and secrets kept in environment variables.

## 🛠️ Tech Stack
Python, FastAPI, MongoDB Atlas, WebSockets, Leaflet.js, Render

## 🧪 How It Works in the Demo
1. On a phone, open the Donor App and click **Enable location & join**.
2. On a laptop, sign in to the Hospital Dashboard and click **Broadcast SOS signal**.
3. On the phone, tap **I'm coming**. The donor appears on the hospital map.

## 💻 Run Locally
```bash
git clone https://github.com/vikash7762/hemolink-live.git
cd hemolink-live
pip install -r requirements.txt
```
Create a `.env` file:
```
MONGO_URL=your_mongodb_connection_string
SECRET_KEY=a_long_random_string
HOSPITAL_PASSWORD=your_password
```
Then run `uvicorn app.main:app --reload` and open http://127.0.0.1:8000

## ⚠️ Limitations
A learning project, not for real emergencies. No phone OTP yet, and donors receive alerts only while the page is open.

---
*Built by Vikash Kumar*