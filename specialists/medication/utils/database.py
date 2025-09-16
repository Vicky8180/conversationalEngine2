from pymongo import MongoClient
from ..models.patient import Patient
from ..config import MONGODB_URL, DATABASE_NAME, COLLECTION_NAME
from typing import Optional
from datetime import datetime

MONGODB_URL="mongodb+srv://vyadav99x1:vyadav99x1@cluster0.dow3tmy.mongodb.net/"
class DatabaseManager:
    def __init__(self):
        print(MONGODB_URL,DATABASE_NAME,COLLECTION_NAME,"<=====Database Initialized Successfully=====>")
        self.client = MongoClient(MONGODB_URL)
        self.db = self.client[DATABASE_NAME]
        self.collection = self.db[COLLECTION_NAME]

    def get_patient_by_id(self, patient_id: str) -> Optional[Patient]:
        """Retrieve patient data by patient_id"""

        try:
            # print(self.collection)
            # patient_data = self.collection.find_one({"patient_id": patient_id})
            # print(patient_data)

            doc = self.collection.find_one({"patient_id": patient_id})
            doc["_id"] = str(doc["_id"])  # Convert ObjectId to str

            if doc:
                patient = Patient(**doc)
                return patient
            return None
        except Exception as e:
            print(f"Error fetching patient: {e}")
            return None

    def get_patient_by_context(self, context: str) -> Optional[Patient]:
        """Extract patient info from context and retrieve from DB"""
        patient_id = context
        if patient_id:
            return self.get_patient_by_id(patient_id)
        return None

    def update_patient_conversation(self, patient_id: str, conversation_entry: str):
        """Add conversation entry to patient record"""
        try:
            self.collection.update_one(
                {"patient_id": patient_id},
                {
                    "$push": {"conversations": conversation_entry},
                    "$set": {"updated_at": datetime.now()}
                }
            )
        except Exception as e:
            print(f"Error updating conversation: {e}")

    def close(self):
        """Close database connection"""
        self.client.close()

