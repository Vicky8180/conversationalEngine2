import google.generativeai as genai
# from dotenv import load_dotenv

# load_dotenv()
# from config import GEMINI_API_KEY, GEMINI_MODEL

GEMINI_API_KEY = "AIzaSyA9R75fBVPN0xfXOlUMZyVLG3XFwY4zvNY"
GEMINI_MODEL = "gemini-1.5-flash"
class GeminiClient:
    def __init__(self):
        genai.configure(api_key=GEMINI_API_KEY)
        self.model = genai.GenerativeModel(GEMINI_MODEL)

    def generate_response(self, prompt: str, max_tokens: int = 1000) -> str:
        """Generate response using Gemini LLM"""
        try:

            response = self.model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    max_output_tokens=max_tokens,
                    temperature=0.1
                )
            )

            return response.text.strip()
        except Exception as e:
            print(f"Error generating response: {e}")
            return ""

    def analyze_intent(self, text: str) -> dict:
        """Analyze user input to determine which modules to invoke"""
        prompt = f"""
        Analyze the following text and determine which medication-related modules should be invoked.

        Text: "{text}"

        Return a JSON response with:
        - "drug_mentioned": true/false (if any drug names are mentioned)
        - "otc_context": true/false (if over-the-counter medications are discussed)
        - "dosage_context": true/false (if dosage-related information is mentioned)
        - "extracted_drugs": list of potential drug names found
        - "extracted_dosages": list of dosage information found

        Focus only on medical/pharmaceutical content. Be concise.
        """

        response = self.generate_response(prompt, max_tokens=200)
        try:
            # Simple parsing - in production, use proper JSON parsing
            result = {
                "drug_mentioned": "drug_mentioned\": true" in response.lower(),
                "otc_context": "otc_context\": true" in response.lower(),
                "dosage_context": "dosage_context\": true" in response.lower(),
                "extracted_drugs": [],
                "extracted_dosages": []
            }
            return result
        except:
            return {
                "drug_mentioned": True,
                "otc_context": False,
                "dosage_context": False,
                "extracted_drugs": [],
                "extracted_dosages": []
            }
