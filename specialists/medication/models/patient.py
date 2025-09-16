from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime
from bson import ObjectId

class Prescription(BaseModel):
    drug: str
    dose: str
    frequency: str
    route: str

class Patient(BaseModel):
    id: Optional[str] = Field(alias="_id")
    patient_id: str
    name: str
    age: int
    gender: str
    conditions: List[str]
    prescriptions: List[Prescription]
    labs: dict
    allergies: List[str]
    dob: str
    contact: int
    conversations: List[str] = []
    created_at: datetime = datetime.now()
    updated_at: datetime = datetime.now()

    class Config:
        populate_by_name = True
        json_encoders = {
            ObjectId: str
        }
