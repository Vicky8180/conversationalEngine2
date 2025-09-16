

# File: modules/otc_safety.py
import json
from typing import List, Dict
from ..models.patient import Patient
from ..config import OTC_REFERENCE_JSON

class OTCSafety:
    def __init__(self):
        self.otc_reference = self._load_otc_reference()

    def _load_otc_reference(self) -> Dict:
        """Load OTC safety reference from JSON file"""
        try:
            with open(OTC_REFERENCE_JSON, 'r') as f:
                return json.load(f)
        except FileNotFoundError:

            return {"otc_drugs": {}, "contraindications": {}, "interactions": {}}

    def fetch_otc_data(self, text: str, patient: Patient) -> Dict:
        """Fetch OTC safety data for analysis"""
        # Extract OTC drugs from text
        mentioned_otc = self._extract_otc_drugs(text)

        if not mentioned_otc:
            return {"message": "No OTC medications identified"}

        otc_data = {
            "mentioned_otc": mentioned_otc,
            "safety_data": [],
            "patient_conditions": patient.conditions if patient else [],
            "current_prescriptions": [p.drug for p in patient.prescriptions] if patient and patient.prescriptions else []
        }

        # Fetch data for each OTC drug
        for otc_drug in mentioned_otc:
            drug_safety_data = self._get_otc_safety_data(otc_drug, patient)
            otc_data["safety_data"].append(drug_safety_data)

        return otc_data

    def _extract_otc_drugs(self, text: str) -> List[str]:
        """Extract OTC drug names from text"""
        common_otc = list(self.otc_reference.get("otc_drugs", {}).keys())

        mentioned_otc = []
        text_lower = text.lower()

        for otc in common_otc:
            if otc.lower() in text_lower:
                mentioned_otc.append(otc)

        return mentioned_otc

    def _get_otc_safety_data(self, otc_drug: str, patient: Patient) -> Dict:
        """Get safety data for specific OTC drug"""
        otc_drugs = self.otc_reference.get("otc_drugs", {})
        drug_info = otc_drugs.get(otc_drug, {})

        safety_data = {
            "drug_name": otc_drug,
            "active_ingredient": drug_info.get("active_ingredient"),
            "common_uses": drug_info.get("uses", []),
            "contraindications": drug_info.get("contraindications", []),
            "age_restrictions": drug_info.get("age_restrictions"),
            "max_daily_dose": drug_info.get("max_daily_dose"),
            "warnings": drug_info.get("warnings", []),
            "drug_interactions": drug_info.get("interactions", [])
        }

        # Add patient-specific contraindications if patient info available
        if patient:
            patient_risks = self._check_patient_specific_risks(otc_drug, patient)
            safety_data["patient_specific_risks"] = patient_risks

        return safety_data

    def _check_patient_specific_risks(self, otc_drug: str, patient: Patient) -> List[str]:
        """Check for patient-specific risks"""
        risks = []

        # Check contraindications with patient conditions
        contraindications = self.otc_reference.get("contraindications", {})
        for condition in patient.conditions:
            if otc_drug in contraindications.get(condition, []):
                risks.append(f"Contraindicated with {condition}")

        # Check interactions with current prescriptions
        interactions = self.otc_reference.get("interactions", {})
        for prescription in patient.prescriptions:
            interaction_key = f"{otc_drug}_{prescription.drug}"
            if interaction_key in interactions:
                risks.append(f"May interact with {prescription.drug}")

        return risks


