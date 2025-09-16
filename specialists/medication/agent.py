

# File: specialists/medication/agent.py
from typing import Dict, Optional, List
from .utils.gemini_client import GeminiClient
from .utils.database import DatabaseManager
from .modules.drug_recognition import DrugRecognition
from .modules.otc_safety import OTCSafety
from .modules.dosage_checker import DosageChecker
from .models.patient import Patient
from common.models import Checkpoint, AgentResult
import json

class MedicationSpecialistAgent:
    def __init__(self):
        self.gemini_client = GeminiClient()
        self.db_manager = DatabaseManager()

        # Initialize modules
        self.drug_recognition = DrugRecognition()
        self.otc_safety = OTCSafety()
        self.dosage_checker = DosageChecker()

    def process_request(self, text: str, context: Dict, checkpoint: Optional[str] = None) -> Dict:
        """
        Main orchestration method that processes user input and routes to appropriate modules
        """
        # Step 1: Get patient information

        patient = self.db_manager.get_patient_by_context("P003")


        # Step 2: Robust intent analysis using LLM
        intent_analysis = self._analyze_intent_with_llm(text)



        # Step 3: Trigger modules based on intent analysis
        module_data = self._trigger_modules_by_intent(text, intent_analysis, patient)


        # Step 4: Generate comprehensive response using LLM
        final_response = self._generate_llm_response(text, intent_analysis, module_data, patient)



        return {
            "response": final_response,
            "module_data": module_data,
            "intent_analysis": intent_analysis,
            "patient_id": patient.patient_id if patient else None,
            "checkpoint": checkpoint
        }


    def _analyze_intent_with_llm(self, text: str) -> Dict:
        """Use LLM for robust intent analysis with better error handling"""
        prompt = f"""
        Analyze the following user query and identify the intents. Return ONLY a valid JSON response with the following structure:
        {{
        "primary_intent": "drug_inquiry|dosage_check|otc_safety|prescription_compliance|general_medication",
        "secondary_intents": ["list of other relevant intents"],
        "mentioned_drugs": ["list of drug names mentioned"],
        "requires_drug_validation": true/false,
        "requires_otc_check": true/false,
        "requires_dosage_check": true/false,
        "patient_context_needed": true/false,
        "urgency_level": "low|medium|high",
        "confidence": 0.0-1.0
       }}

       User Query: "{text}"

       Be precise in identifying drug names and determining what type of medication assistance is needed.
        Return ONLY the JSON, no additional text or explanation.
       """

        try:

            response = self.gemini_client.generate_response(prompt, max_tokens=500)


            if not response:
                return self._default_intent()

        # Clean the response - remove any markdown formatting or extra text
            cleaned_response = response.strip()

        # If response starts with ```json, extract just the JSON part
            if cleaned_response.startswith('```json'):
                cleaned_response = cleaned_response.replace('```json', '').replace('```', '').strip()
            elif cleaned_response.startswith('```'):
                cleaned_response = cleaned_response.replace('```', '').strip()

        # Try to parse JSON
            try:
                parsed_intent = json.loads(cleaned_response)

            # Validate the parsed intent has required fields
                required_fields = ['primary_intent', 'mentioned_drugs', 'requires_drug_validation']
                if all(field in parsed_intent for field in required_fields):
                    return parsed_intent
                else:
                    print(f"Missing required fields in parsed intent: {parsed_intent}")
                    return self._default_intent()

            except json.JSONDecodeError as e:
                print(f"JSON decode error: {e}")

                return self._default_intent()

        except Exception as e:
            print(f"Unexpected error in intent analysis: {e}")
            return self._default_intent()

    def _default_intent(self) -> Dict:
        """Default intent structure for fallback"""
        return {
            "primary_intent": "general_medication",
            "secondary_intents": [],
            "mentioned_drugs": [],
            "requires_drug_validation": False,
            "requires_otc_check": False,
            "requires_dosage_check": False,
            "patient_context_needed": True,
            "urgency_level": "low",
            "confidence": 0.5
        }

    def _trigger_modules_by_intent(self, text: str, intent_analysis: Dict, patient: Patient) -> Dict:
        """Trigger appropriate modules based on intent analysis results"""
        module_data = {}

        # Drug Recognition Module - Always run first if drugs are mentioned
        if intent_analysis.get("requires_drug_validation") or intent_analysis.get("mentioned_drugs"):
            mentioned_drugs = intent_analysis.get("mentioned_drugs", [])
            if mentioned_drugs:
                drug_validation_data = self.drug_recognition.fetch_drug_data(mentioned_drugs)
                module_data["drug_validation"] = drug_validation_data

                # Only proceed with other modules if drugs are valid
                valid_drugs = [d for d in drug_validation_data if d.get("valid", False)]
                if not valid_drugs and intent_analysis.get("requires_drug_validation"):
                    return module_data  # Stop processing if no valid drugs found

        # OTC Safety Module
        if intent_analysis.get("requires_otc_check"):
            otc_data = self.otc_safety.fetch_otc_data(text, patient)
            module_data["otc_safety"] = otc_data

        # Dosage Checker Module
        if intent_analysis.get("requires_dosage_check"):
            dosage_data = self.dosage_checker.fetch_dosage_data(text, patient)
            module_data["dosage_compliance"] = dosage_data

        return module_data



    def _generate_llm_response(self, text: str, intent_analysis: Dict, module_data: Dict, patient: Patient) -> Dict:
        """Generate comprehensive response using LLM with all gathered data"""

        patient_context = self._format_patient_context(patient) if patient else "No patient information available"

        module_context = self._format_module_data(module_data)




        prompt = f"""
You are a senior clinical pharmacology specialist responsible for generating a detailed, structured, and actionable medication summary for a primary care provider. You must analyze all available data and deliver a precise and professional clinical summary, strictly following the format below.

PATIENT INFORMATION:
{patient_context}

USER QUERY:
"{text}"

MODULE DATA:
{module_context}

OBJECTIVE:
Generate a single, comprehensive clinical summary that includes—but is not limited to—the following:

1. **Current Medication Profile**:
   - List all prescribed and over-the-counter (OTC) medications
   - Include dosage, frequency, and route of administration

2. **Dosage Evaluation**:
   - Identify therapeutic, subtherapeutic, or excessive dosages

3. **Prescription Adherence**:
   - Assess if the patient is following the prescribed regimen
   - Note any missed doses or inconsistencies

4. **OTC & Supplement Interactions**:
   - Flag any risks from non-prescription meds or supplements

5. **Medical History & Risk Profile**:
   - Integrate known conditions and previous medication responses
   - Check for contraindications and known allergies

6. **Clinical Risk Assessment**:
   - Highlight potential or active drug-drug or drug-condition interactions
   - Identify safety risks, such as toxicity or non-compliance

7. **Recommendations**:
   - Provide clear next steps for the primary agent
   - Focus on safety interventions, regimen optimization, or required monitoring

RESPONSE FORMAT:
Return ONLY a well-formatted, valid JSON (no markdown, no extra text), following this schema:

{{
    "message": "A professional, in-depth clinical summary integrating current medication intake, dosage assessments, adherence status, OTC usage, patient history, risks, and physician-ready recommendations.",
    "priority": "info" | "warning" | "alert",
    "action_required": true | false,
    "recommendations": ["Actionable recommendations tailored for the primary care agent"],
    "warnings": ["Critical safety alerts, contraindications, or non-compliance risks"]
}}

IMPORTANT:
- The `"message"` field must contain a **natural language summary** that flows like a medical chart note or handoff to another provider.
- DO NOT use list or bullet format in `"message"`—use complete sentences and professional tone.
- All fields MUST be completed based on the provided data.
- Be precise, concise, and clinically relevant.

BEGIN GENERATING THE CLINICAL SUMMARY NOW.
"""

        try:

            response = self.gemini_client.generate_response(prompt, max_tokens=1000)



            cleaned_response = self._clean_json_response(response)

            parsed_response = json.loads(cleaned_response) if cleaned_response else self._default_response()


            return parsed_response

        except json.JSONDecodeError as e:
            return self._default_response()
        except Exception as e:
            print(f"General Error: {e}")
            return self._default_response()

    def _clean_json_response(self, response: str) -> str:
        """Clean LLM response to extract valid JSON"""
        if not response:
            return ""

    # Remove markdown code blocks
        response = response.strip()

    # Remove ```json at the start
        if response.startswith('```json'):
            response = response[7:]  # Remove ```json
        elif response.startswith('```'):
            response = response[3:]   # Remove ```

    # Remove ``` at the end
        if response.endswith('```'):
            response = response[:-3]

    # Strip whitespace
        response = response.strip()

    # Try to find JSON content between curly braces
        start_idx = response.find('{')
        end_idx = response.rfind('}')

        if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
            response = response[start_idx:end_idx + 1]

        return response

    def _default_response(self) -> Dict:
        """Return default response when LLM fails"""
        return {
        "message": "I understand you're asking about medications. Could you please provide more specific details about the medication or concern you'd like me to help with?",
        "priority": "info",
        "action_required": False,
        "recommendations": ["Please provide more specific medication details"],
        "warnings": []
    }





    def _format_patient_context(self, patient: Patient) -> str:
        """Format patient information for LLM context"""
        if not patient:
            return "No patient information available"

        conditions = ", ".join(patient.conditions) if patient.conditions else "None"
        prescriptions = ", ".join([f"{p.drug} {p.dose} {p.frequency}" for p in patient.prescriptions]) if patient.prescriptions else "None"

        return f"""
        Patient ID: {patient.patient_id}
        Name: {patient.name}
        Age: {patient.age}
        Conditions: {conditions}
        Current Prescriptions: {prescriptions}
        """

    def _format_module_data(self, module_data: Dict) -> str:
        """Format module data for LLM context"""
        if not module_data:
            return "No module data available"

        formatted_data = []

        for module_name, data in module_data.items():
            formatted_data.append(f"{module_name.upper()}:")
            formatted_data.append(json.dumps(data, indent=2))
            formatted_data.append("")

        return "\n".join(formatted_data)



    def close(self):
        """Clean up resources"""
        self.db_manager.close()


# Global agent instance
_agent = None

def get_agent():
    """Get or create the medication specialist agent"""
    global _agent
    if _agent is None:
        _agent = MedicationSpecialistAgent()
    return _agent

async def process_message(text: str, checkpoint: Optional[Checkpoint] = None, context: List[Dict[str, str]] = []) -> AgentResult:
    """
    Process message with medication specialist agent
    """
    try:
        agent = get_agent()

        # Convert context list to dict format expected by the agent

        context_dict = {}
        for ctx in context:
            context_dict.update(ctx)

        # Process the request
        result = agent.process_request(
            text=text,
            context=context_dict,
            checkpoint=checkpoint if checkpoint else None
        )

        print("medication=1.3")

        # Extract response details
        response_data = result["response"]

        action_required = response_data.get("action_required", False)

        return AgentResult(
            agent_name="MedicationSpecialist",
            status="success",
            result_payload={
                "module_data": result["module_data"],
                "intent_analysis": result["intent_analysis"],
                "patient_id": result["patient_id"],
                "priority": response_data.get("priority", "info"),
                "recommendations": response_data.get("recommendations", []),
                "warnings": response_data.get("warnings", [])
            },
            message_to_user=response_data["message"],
            action_required=action_required
        )

    except Exception as e:
        return AgentResult(
            agent_name="MedicationSpecialist",
            status="error",
            result_payload={
                "error": str(e)
            },
            message_to_user=f"Error processing medication request: {str(e)}",
            action_required=True
        )

