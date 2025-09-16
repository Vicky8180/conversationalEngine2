
# File: classifier/main.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import httpx

from classifier.model import classify_query

app = FastAPI(title="Medical Query Classifier")

class Query(BaseModel):
    text: str

class ClassificationResult(BaseModel):
    is_medical: bool
    confidence: float

@app.post("/classify", response_model=ClassificationResult)
async def classify_endpoint(query: Query):

    """Classify if a patient query is medical or non-medical"""
    try:

        is_medical, confidence = await classify_query(query.text)
        return ClassificationResult(is_medical=is_medical, confidence=confidence)
    except Exception as e:

        raise HTTPException(status_code=500, detail=f"Classification error: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
