# file: specialists/privacy/controller.py

from common.models import Patient
from pymongo import MongoClient
import os
import asyncio
import concurrent.futures
import logging
from typing import Optional, Dict, Any
# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# MongoDB connection
MONGO_URI = os.getenv("MONGO_URI", "mongodb+srv://vyadav99x1:vyadav99x1@cluster0.dow3tmy.mongodb.net/")

class SyncDatabaseManager:
    _instance = None
    _client = None
    _executor = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(SyncDatabaseManager, cls).__new__(cls)
            cls._instance._executor = concurrent.futures.ThreadPoolExecutor(max_workers=5)
        return cls._instance

    def get_client(self):
        if self._client is None:
            try:
                self._client = MongoClient(MONGO_URI)
                logger.info("MongoDB client initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize MongoDB client: {e}")
                raise
        return self._client

    def get_database(self, db_name="conversionalEngine"):
        return self.get_client()[db_name]

    def get_collection(self, collection_name="patients", db_name="conversionalEngine"):
        return self.get_database(db_name)[collection_name]

# Initialize database manager
db_manager = SyncDatabaseManager()

def _test_connection_sync():
    """Synchronous connection test"""
    try:
        client = db_manager.get_client()
        client.admin.command('ping')
        return True
    except Exception as e:
        logger.error(f"MongoDB connection failed: {e}")
        return False

async def test_connection():
    """Test MongoDB connection asynchronously"""
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(db_manager._executor, _test_connection_sync)

def _insert_patient_sync(patient_data):
    """Synchronous patient insertion"""
    try:
        collection = db_manager.get_collection()
        result = collection.insert_one(patient_data)
        logger.info(f"Patient data inserted with ID: {result.inserted_id}")
        return str(result.inserted_id)
    except Exception as e:
        logger.error(f"Failed to insert patient data: {e}")
        raise

async def insert_patient_data(patient: Patient) -> str:
    """Insert patient data into MongoDB asynchronously"""
    loop = asyncio.get_event_loop()
    data = patient.dict()
    return await loop.run_in_executor(db_manager._executor, _insert_patient_sync, data)

def _get_patient_by_id_sync(patient_id):
    """Synchronous patient retrieval"""
    try:
        from bson import ObjectId
        collection = db_manager.get_collection()
        patient = collection.find_one({"_id": ObjectId(patient_id)})
        return patient
    except Exception as e:
        logger.error(f"Failed to retrieve patient: {e}")
        raise

async def get_patient_by_id(patient_id: str):
    """Retrieve patient by ID asynchronously"""
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(db_manager._executor, _get_patient_by_id_sync, patient_id)


def _verify_user_sync(fullname: str, dob: str, number: str) -> Dict[str, Any]:
    """Synchronous user verification logic"""
    try:
        collection = db_manager.get_collection()

        # Create query to match user by fullname, dob, and contact
        query = {
            "name": {"$regex": f"^{fullname}$", "$options": "i"},  # Case-insensitive exact match
            "dob": dob,
            "contact": int(number)  # Changed from "number" to "contact"
        }

        # Find user in database - use find_one() instead of find()

        user = collection.find_one(query)  # This returns a document or None


        if user:
            logger.info(f"User found: {fullname}")
            return {
                "exists": True,
                "user_id": str(user.get("_id")),
                "user_data": {
                    "name": user.get("name"),
                    "dob": user.get("dob"),
                    "contact": user.get("contact")  # Changed from "number" to "contact"
                }
            }
        else:
            logger.info(f"User not found: {fullname}")
            return {
                "exists": False,
                "user_id": None,
                "user_data": None
            }

    except Exception as e:
        logger.error(f"Error verifying user: {e}")
        raise Exception(f"Database verification failed: {str(e)}")



async def verify_user_exists(fullname: str, dob: str, number: str) -> Dict[str, Any]:
    """Verify if user exists in database asynchronously"""

    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(db_manager._executor, _verify_user_sync, fullname, dob, number)
