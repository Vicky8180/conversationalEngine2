
# File: modules/dosage_checker.py
import json
import re
from typing import List, Dict
from ..models.patient import Patient
from ..config import DOSAGE_GUIDELINES_JSON

class DosageChecker:
    def __init__(self):
        self.dosage_guidelines = self._load_dosage_guidelines()

    def _load_dosage_guidelines(self) -> Dict:
        """Load dosage guidelines from JSON file"""
        try:
            with open(DOSAGE_GUIDELINES_JSON, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            print(f"Warning: {DOSAGE_GUIDELINES_JSON} not found. Using empty guidelines.")
            return {"guidelines": {}, "standard_dosages": {}}

    def fetch_dosage_data(self, text: str, patient: Patient) -> Dict:
        """Fetch dosage-related data for analysis"""
        if not patient or not patient.prescriptions:
            return {"message": "No prescription information available"}

        dosage_data = {
            "patient_prescriptions": [],
            "mentioned_dosages": self._extract_dosage_from_text(text),
            "standard_guidelines": {},
            "compliance_flags": []
        }

        # Get patient prescription data
        for prescription in patient.prescriptions:
            prescription_data = {
                "drug": prescription.drug,
                "prescribed_dose": prescription.dose,
                "prescribed_frequency": prescription.frequency,
                "standard_dosage": self._get_standard_dosage(prescription.drug),
                "patient_specific_factors": self._get_patient_factors(prescription.drug, patient)
            }
            dosage_data["patient_prescriptions"].append(prescription_data)

        return dosage_data

    def _extract_dosage_from_text(self, text: str) -> List[Dict]:
        """Extract dosage information mentioned in text"""
        dosage_patterns = {
            'amount': r'(\d+(?:\.\d+)?)\s*(mg|g|ml|tablet|pill|capsule)s?',
            'frequency': r'(\d+|once|twice|thrice|four times?)\s*(?:times?)?\s*(?:daily|per day|a day|day)',
            'timing': r'(morning|evening|night|bedtime|with food|after food|before food)'
        }

        extracted_dosages = []

        for category, pattern in dosage_patterns.items():
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                if isinstance(match, tuple):
                    extracted_dosages.append({
                        'category': category,
                        'value': match[0],
                        'unit': match[1] if len(match) > 1 else ''
                    })
                else:
                    extracted_dosages.append({
                        'category': category,
                        'value': match,
                        'unit': ''
                    })

        return extracted_dosages

    def _get_standard_dosage(self, drug_name: str) -> Dict:
        """Get standard dosage guidelines for a drug"""
        guidelines = self.dosage_guidelines.get("standard_dosages", {})
        return guidelines.get(drug_name.lower(), {
            "adult_dose": "Not available",
            "pediatric_dose": "Not available",
            "elderly_dose": "Not available",
            "max_daily_dose": "Not available"
        })

    def _get_patient_factors(self, drug_name: str, patient: Patient) -> Dict:
        """Get patient-specific dosage factors"""
        factors = {
            "age_group": "adult",
            "weight_considerations": False,
            "kidney_function": "normal",
            "liver_function": "normal",
            "condition_adjustments": []
        }

        # Determine age group
        if patient.age < 18:
            factors["age_group"] = "pediatric"
        elif patient.age > 65:
            factors["age_group"] = "elderly"

        # Check for conditions that affect dosing
        dosing_conditions = ["kidney disease", "liver disease", "heart failure"]
        for condition in patient.conditions:
            if any(dc in condition.lower() for dc in dosing_conditions):
                factors["condition_adjustments"].append(condition)

        return factors
