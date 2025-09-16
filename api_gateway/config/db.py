# api_gateway/config/db.py
from pymongo import MongoClient
from pymongo.database import Database
import os

class DatabaseConnection:
    _instance = None
    _db = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(DatabaseConnection, cls).__new__(cls)
        return cls._instance

    def __init__(self):
        if self._db is None:
            mongo_uri = os.getenv("MONGODB_URI", "mongodb+srv://vyadav99x1:vyadav99x1@cluster0.dow3tmy.mongodb.net/")
            db_name = os.getenv("DATABASE_NAME", "conversionalEngine")

            self.client = MongoClient(mongo_uri)
            self._db = self.client[db_name]

            # Create indexes
            self._create_indexes()

    def _create_indexes(self):
        """Create database indexes for better performance"""
        # Hospitals indexes
        self._db.hospitals.create_index("email", unique=True)
        self._db.hospitals.create_index("hospital_unique_identity", unique=True)

        # Users indexes
        self._db.users.create_index("email", unique=True)
        self._db.users.create_index("hospital_id")
        self._db.users.create_index([("hospital_id", 1), ("role", 1)])

        # Refresh tokens indexes
        self._db.refresh_tokens.create_index("token", unique=True)
        self._db.refresh_tokens.create_index("user_id")
        self._db.refresh_tokens.create_index("expires_at", expireAfterSeconds=0)

    @property
    def db(self) -> Database:
        return self._db

def get_database() -> Database:
    """Get database instance"""
    return DatabaseConnection().db
