
# --- REAL MONGO CONNECTION CODE ---
import os
import logging
from pymongo import MongoClient
from dotenv import load_dotenv
from typing import Any

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("shared.db.mongo")

load_dotenv()
MONGODB_URI = os.getenv("MONGODB_URI")
DB_NAME = os.getenv("MONGO_DB")
_client = None
_db = None

def get_mongo_client() -> MongoClient:
    global _client
    if _client is None:
        logger.info(f"Connecting to MongoDB at {MONGODB_URI}...")
        try:
            _client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=5000)
            _client.admin.command('ping')
            logger.info("MongoDB connection established successfully.")
        except Exception as e:
            logger.error(f"MongoDB connection failed: {e}")
            raise
    return _client

def get_mongo_db() -> Any:
    global _db
    if _db is None:
        _db = get_mongo_client()[DB_NAME]
    return _db

def get_mongo_collection(name: str) -> Any:
    logger.info(f"Getting collection: {name}")
    return get_mongo_db()[name]
