import os
import motor.motor_asyncio
from dotenv import load_dotenv

load_dotenv()
MONGO_URL = os.environ["MONGO_URL"]

client = motor.motor_asyncio.AsyncIOMotorClient(MONGO_URL)
db = client.hemolink_db

users = users_collection = db.get_collection("users")
requests = requests_collection = db.get_collection("requests")