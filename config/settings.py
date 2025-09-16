# File: config/settings.py
import os
from pydantic import BaseSettings

class Settings(BaseSettings):
    # API settings
    API_PORT: int = 8000

    # Service URLs
    CLASSIFIER_SERVICE_URL: str = "http://localhost:8001"
    ORCHESTRATOR_SERVICE_URL: str = "http://localhost:8002"
    CHECKPOINT_SERVICE_URL: str = "http://localhost:8003"
    SPECIALISTS_SERVICE_URL: str = "http://localhost:8004"
    MEMORY_SERVICE_URL: str = "http://localhost:8005"
    SUMMARY_SERVICE_URL: str = "http://localhost:8006"

    # Database settings
    REDIS_URL: str = "redis://redis:6379"
    MONGODB_URL: str = "mongodb://mongodb:27017"

    # Pinecone settings
    PINECONE_API_KEY: str = os.environ.get("PINECONE_API_KEY", "YOUR_PINECONE_API_KEY")
    PINECONE_ENVIRONMENT: str = os.environ.get("PINECONE_ENVIRONMENT", "us-west1-gcp")

    # Gemini API
    GEMINI_API_KEY: str = os.environ.get("GEMINI_API_KEY", "AIzaSyA9R75fBVPN0xfXOlUMZyVLG3XFwY4zvNY")
    GEMINI_MODEL: str = "gemini-pro"

    class Config:
        env_file = ".env"

settings = Settings()
