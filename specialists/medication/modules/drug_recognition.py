

# File: modules/drug_recognition.py
import json
from typing import List, Dict
from ..config import DRUGS_JSON

class DrugRecognition:
    def __init__(self):
        self.drugs_db = self._load_drugs_database()

    def _load_drugs_database(self) -> Dict:
        """Load drugs database from JSON file"""
        try:
            with open(DRUGS_JSON, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            print(f"Warning: {DRUGS_JSON} not found. Using empty database.")
            return {"drugs": [], "aliases": {}, "interactions": {}, "contraindications": {}}

    def fetch_drug_data(self, drug_names: List[str]) -> List[Dict]:
        """Fetch comprehensive drug data from database"""
        results = []

        for drug_name in drug_names:
            drug_data = self._get_drug_info(drug_name.lower().strip())
            results.append(drug_data)

        return results

    def _get_drug_info(self, drug_name: str) -> Dict:
        """Get complete drug information from database"""
        # Search in main drugs list
        for drug in self.drugs_db.get("drugs", []):
            if isinstance(drug, dict):
                if drug.get("name", "").lower() == drug_name:
                    return {
                        "valid": True,
                        "drug_name": drug.get("name"),
                        "generic_name": drug.get("generic_name"),
                        "drug_class": drug.get("class"),
                        "common_uses": drug.get("uses", []),
                        "side_effects": drug.get("side_effects", []),
                        "contraindications": drug.get("contraindications", []),
                        "interactions": drug.get("interactions", []),
                        "dosage_forms": drug.get("dosage_forms", [])
                    }
            elif isinstance(drug, str) and drug.lower() == drug_name:
                return {
                    "valid": True,
                    "drug_name": drug,
                    "generic_name": None,
                    "drug_class": None,
                    "common_uses": [],
                    "side_effects": [],
                    "contraindications": [],
                    "interactions": [],
                    "dosage_forms": []
                }

        # Check aliases
        aliases = self.drugs_db.get("aliases", {})
        for alias, main_drug in aliases.items():
            if alias.lower() == drug_name:
                return self._get_drug_info(main_drug.lower())

        # Drug not found
        return {
            "valid": False,
            "drug_name": drug_name,
            "error": "Drug not found in database",
            "suggestions": self._get_similar_drugs(drug_name)
        }

    def _get_similar_drugs(self, drug_name: str) -> List[str]:
        """Get similar drug names for suggestions"""
        suggestions = []
        drugs_list = self.drugs_db.get("drugs", [])

        for drug in drugs_list[:5]:  # Limit to 5 suggestions
            if isinstance(drug, dict):
                suggestions.append(drug.get("name", ""))
            elif isinstance(drug, str):
                suggestions.append(drug)

        return suggestions
