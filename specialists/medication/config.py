import os
from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), '.env'))

# Gemini API Configuration
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = "gemini-1.5-flash"

# MongoDB Configuration
MONGODB_URL = os.getenv("MONGODB_URL", "mongodb+srv://vyadav99x1:vyadav99x1@cluster0.dow3tmy.mongodb.net/")
DATABASE_NAME = os.getenv("DATABASE_NAME", "conversionalEngine")
COLLECTION_NAME = os.getenv("COLLECTION_NAME", "patients")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# File paths relative to the config file location
DATA_DIR = os.path.join(BASE_DIR, "data")
DRUGS_JSON = os.path.join(DATA_DIR, "drugs.json")
OTC_REFERENCE_JSON = os.path.join(DATA_DIR, "otc_reference.json")
DOSAGE_GUIDELINES_JSON = os.path.join(DATA_DIR, "dosage_guidelines.json")

# Fuzzy matching threshold
FUZZY_MATCH_THRESHOLD = 80

# Response templates
UNCLEAR_MEDICATION_MSG = "The medication name you provided seems unclear. Can you please confirm the correct name?"
