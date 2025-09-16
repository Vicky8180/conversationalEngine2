# File: modules/prescription_adherence.py
import json
import re
from typing import Dict, List, Optional
from datetime import datetime, timedelta
import logging
from ..models.patient import Patient, Prescription
from ..utils.gemini_client import GeminiClient

logger = logging.getLogger(__name__)

class PrescriptionAdherence:
    def __init__(self):
        self.gemini_client = GeminiClient()

    def analyze_adherence(self, text: str, patient: Patient) -> Dict:
        """Analyze prescription adherence based on patient message"""
        if not patient or not patient.prescriptions:
            return {
                "status": "no_prescriptions",
                "message": "No prescription information available for analysis",
                "adherence_score": 0,
                "issues": [],
                "recommendations": []
            }

        try:
            # Extract medication mentions and dosing information from text
            mentioned_meds = self._extract_medication_mentions(text, patient.prescriptions)

            # Analyze adherence patterns
            adherence_analysis = self._analyze_adherence_patterns(text, mentioned_meds, patient)

            # Generate recommendations using LLM
            recommendations = self._generate_adherence_recommendations(text, adherence_analysis, patient)

            return {
                "status": "analyzed",
                "mentioned_medications": mentioned_meds,
                "adherence_analysis": adherence_analysis,
                "recommendations": recommendations,
                "requires_intervention": adherence_analysis.get("critical_issues", False),
                "adherence_score": adherence_analysis.get("adherence_score", 0)
            }

        except Exception as e:
            logger.error(f"Error in adherence analysis: {e}")
            return {
                "status": "error",
                "message": f"Error analyzing adherence: {str(e)}",
                "adherence_score": 0,
                "issues": [],
                "recommendations": []
            }

    def _extract_medication_mentions(self, text: str, prescriptions: List[Prescription]) -> List[Dict]:
        """Extract medication mentions from patient text"""
        mentioned_meds = []
        text_lower = text.lower()

        for prescription in prescriptions:
            drug_name = prescription.drug.lower()

            # Check if medication is mentioned
            if drug_name in text_lower:
                # Extract dosing information if present
                dosing_info = self._extract_dosing_info(text, prescription.drug)

                mentioned_meds.append({
                    "drug_name": prescription.drug,
                    "prescribed_dose": prescription.dose,
                    "prescribed_frequency": prescription.frequency,
                    "mentioned_dose": dosing_info.get("dose"),
                    "mentioned_frequency": dosing_info.get("frequency"),
                    "mentioned_context": dosing_info.get("context", "")
                })

        return mentioned_meds

    def _extract_dosing_info(self, text: str, drug_name: str) -> Dict:
        """Extract dosing information from text using regex patterns"""
        dosing_info = {"dose": None, "frequency": None, "context": ""}

        # Common dosing patterns
        dose_patterns = [
            r'(\d+\.?\d*)\s*(?:mg|mcg|g|ml|tablets?|pills?|capsules?)',
            r'(?:take|taking|took)\s+(\d+)',
            r'(\d+)\s+(?:times?|x)\s+(?:daily|day|week)'
        ]

        frequency_patterns = [
            r'(?:once|twice|three times?|four times?)\s+(?:daily|day|a day)',
            r'(?:every|each)\s+(\d+)\s+hours?',
            r'(?:morning|evening|night|bedtime)',
            r'(?:with|after|before)\s+(?:meals?|food|breakfast|lunch|dinner)'
        ]

        # Extract dose information
        for pattern in dose_patterns:
            match = re.search(pattern, text.lower())
            if match:
                dosing_info["dose"] = match.group(1)
                break

        # Extract frequency information
        for pattern in frequency_patterns:
            match = re.search(pattern, text.lower())
            if match:
                dosing_info["frequency"] = match.group(0)
                break

        # Extract context around the drug mention
        drug_index = text.lower().find(drug_name.lower())
        if drug_index != -1:
            start = max(0, drug_index - 50)
            end = min(len(text), drug_index + len(drug_name) + 50)
            dosing_info["context"] = text[start:end].strip()

        return dosing_info

    def _analyze_adherence_patterns(self, text: str, mentioned_meds: List[Dict], patient: Patient) -> Dict:
        """Analyze adherence patterns and identify issues"""
        analysis = {
            "adherence_score": 100,  # Start with perfect score
            "issues": [],
            "critical_issues": False,
            "patterns": []
        }

        # Check for common adherence issues
        adherence_issues = self._detect_adherence_issues(text, mentioned_meds)
        analysis["issues"].extend(adherence_issues)

        # Calculate adherence score based on issues
        if adherence_issues:
            analysis["adherence_score"] = max(0, 100 - (len(adherence_issues) * 20))

        # Check for critical issues that require immediate intervention
        critical_keywords = [
            "double dose", "twice the amount", "extra dose", "overdose",
            "stopped taking", "quit taking", "forgot for days", "ran out"
        ]

        for keyword in critical_keywords:
            if keyword in text.lower():
                analysis["critical_issues"] = True
                analysis["adherence_score"] = min(analysis["adherence_score"], 30)
                break

        return analysis

    def _detect_adherence_issues(self, text: str, mentioned_meds: List[Dict]) -> List[str]:
        """Detect specific adherence issues"""
        issues = []
        text_lower = text.lower()

        # Common adherence issue patterns
        issue_patterns = {
            "missed_dose": [
                "forgot to take", "missed dose", "skipped", "forgot dose"
            ],
            "double_dose": [
                "took twice", "double dose", "took again", "extra dose"
            ],
            "wrong_frequency": [
                "take when needed", "as needed", "prn", "only when"
            ],
            "stopped_medication": [
                "stopped taking", "quit taking", "discontinued", "no longer take"
            ],
            "ran_out": [
                "ran out", "out of pills", "no more", "prescription expired"
            ],
            "side_effects": [
                "side effects", "makes me sick", "feel bad", "nausea"
            ]
        }

        for issue_type, patterns in issue_patterns.items():
            for pattern in patterns:
                if pattern in text_lower:
                    issues.append(issue_type)
                    break

        # Check for dose discrepancies
        for med in mentioned_meds:
            if med["mentioned_dose"] and med["prescribed_dose"]:
                if med["mentioned_dose"] != med["prescribed_dose"]:
                    issues.append("dose_discrepancy")

        return list(set(issues))  # Remove duplicates

    def _generate_adherence_recommendations(self, text: str, analysis: Dict, patient: Patient) -> Dict:
        """Generate personalized adherence recommendations using LLM"""

        # Prepare context for LLM
        patient_info = f"Patient: {patient.name}, Age: {patient.age}"
        prescriptions = [f"{p.drug} {p.dose} {p.frequency}" for p in patient.prescriptions]
        prescription_info = "Prescriptions: " + ", ".join(prescriptions)

        prompt = f"""
        Generate adherence recommendations using motivational interviewing techniques for this patient.

        {patient_info}
        {prescription_info}

        Patient Message: "{text}"

        Identified Issues: {', '.join(analysis.get('issues', []))}
        Adherence Score: {analysis.get('adherence_score', 0)}/100

        Provide JSON response:
        {{
            "primary_message": "Empathetic, non-judgmental response using motivational interviewing",
            "specific_recommendations": ["actionable steps to improve adherence"],
            "educational_points": ["key information about their medications"],
            "support_strategies": ["practical tips for remembering medications"],
            "follow_up_needed": true/false,
            "urgency_level": "low|medium|high"
        }}

        Use motivational interviewing principles:
        - Express empathy and understanding
        - Avoid lecturing or being judgmental
        - Support patient autonomy
        - Provide practical, achievable solutions
        - Acknowledge challenges they face
        """

        try:
            response = self.gemini_client.generate_response(prompt, max_tokens=400)
            if response:
                cleaned = response.strip()
                if cleaned.startswith('```json'):
                    cleaned = cleaned.replace('```json', '').replace('```', '').strip()
                return json.loads(cleaned)
            else:
                return self._default_recommendations()
        except Exception as e:
            logger.error(f"Error generating recommendations: {e}")
            return self._default_recommendations()

    def _default_recommendations(self) -> Dict:
        """Default recommendations structure"""
        return {
            "primary_message": "I understand managing medications can be challenging. Let's work together to find strategies that work for you.",
            "specific_recommendations": [
                "Set daily reminders on your phone for medication times",
                "Use a pill organizer to track your weekly medications",
                "Keep a medication journal to track when you take each dose"
            ],
            "educational_points": [
                "Taking medications as prescribed helps them work most effectively",
                "If you have concerns about side effects, please discuss with your healthcare provider"
            ],
            "support_strategies": [
                "Link taking medications to daily routines like brushing teeth",
                "Ask family members to help remind you if needed"
            ],
            "follow_up_needed": True,
            "urgency_level": "medium"
        }
