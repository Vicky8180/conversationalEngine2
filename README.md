
# Conversational Engine - Medical AI Services

>This repository provides a modular, multi-service conversational AI engine tailored for medical and healthcare applications. The system is built using FastAPI and Uvicorn, and follows a microservices architecture for scalability, maintainability, and extensibility.

---

## Overview

The engine consists of several independent services, each responsible for a specific domain or function. These services communicate via HTTP APIs and can be run together or individually. The architecture supports:
- Centralized API gateway for routing and authentication
- Specialized agents for medical domains (primary care, nutrition, medication, privacy, etc.)
- Persistent and vector memory using MongoDB, Redis, and Pinecone
- Rule-based event detection and classification
- Plan management, rate limiting, and validation
- Summarization and checkpointing utilities

---

## Main Components

- **API Gateway** (`api_gateway/`): Entry point for all API requests. Handles routing, authentication, and middleware.
- **Classifier** (`classifier/`): Performs classification tasks on medical data and conversations.
- **Orchestrator** (`orchestrator/`): Manages agent workflows, state, and service coordination.
- **Checkpoint** (`checkpoint/`): Provides checkpointing and generator utilities for conversation management.
- **Summary Service** (`summary/`): Generates summaries of medical conversations and data.
- **Memory Service** (`memory/`): Integrates with MongoDB, Redis, and Pinecone for persistent and vector memory.
- **Plan Manager** (`plan_manager/`): Manages plans, rate limiting, and validation for medical workflows.
- **Detector Service** (`detector/`): Rule engine for detecting medical events and triggers.
- **Specialists** (`specialists/`): Domain-specific agents for:
  - Primary care
  - Nutrition
  - Medication (with dosage guidelines, drug recognition, OTC safety, prescription adherence)
  - Privacy
  - Human intervention
  - Checklist
  - Follow-up
- **Common Utilities** (`common/`, `shared/`): Shared models, clients, and helper functions.
- **Configuration** (`config/`): Customer, plan, and settings configuration files.

---

## Directory Structure

```
conversationalEngine/
├── api_gateway/
│   ├── main.py
│   ├── api/
│   ├── config/
│   ├── middlewares/
│   ├── routes/
│   ├── src/
│   └── utils/
├── checkpoint/
├── classifier/
├── common/
├── config/
├── detector/
├── memory/
├── orchestrator/
├── plan_manager/
├── shared/
├── specialists/
│   ├── checklist/
│   ├── followUp/
│   ├── human_intervention/
│   ├── medication/
│   ├── nutrition/
│   ├── primary/
│   ├── privacy/
├── summary/
├── requirements.txt
├── run_dev.py
```

---

## Getting Started

### Prerequisites
- Python 3.11 or higher
- MongoDB (for persistent memory)
- Redis (for caching and fast memory)
- Pinecone (for vector memory, if required)

### Installation
1. Clone the repository:
   ```powershell
   git clone <repo-url>
   cd conversationalEngine
   ```
2. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```

---

## Running Services

### Start All Services (Development)
Use the provided runner script to launch all services in parallel:
```powershell
python run_dev.py
```
This will start each FastAPI microservice in its own thread and port, as defined in `run_dev.py`.

### Start Individual Service
To run a specific service (e.g., API Gateway):
```powershell
uvicorn api_gateway.main:app --host 0.0.0.0 --port 8000
```
Replace the module and port as needed for other services.

---

## Configuration & Environment

- Service ports and modules are defined in `run_dev.py`.
- Environment variables and secrets should be managed via `.env` files in relevant modules (e.g., `specialists/medication/.env`).
- Database and external service credentials should be set up before running memory-related services.

---

## Key Dependencies

- FastAPI
- Uvicorn
- Pydantic
- Motor, PyMongo
- Redis, aioredis
- Pinecone
- Google Generative AI
- Sentence Transformers
- FuzzyWuzzy, python-Levenshtein
- NumPy

See `requirements.txt` for the full list and versions.

---

## Service Ports (Default)

| Service                  | Port  |
|--------------------------|-------|
| API Gateway              | 8000  |
| Classifier               | 8001  |
| Orchestrator             | 8002  |
| Checkpoint               | 8003  |
| Primary Specialist       | 8004  |
| Nutrition Specialist     | 8005  |
| Human Intervention       | 8006  |
| Checklist Specialist     | 8007  |
| FollowUp Specialist      | 8008  |
| Summary Service          | 8009  |
| Memory Service           | 8010  |
| Privacy Specialist       | 8011  |
| Medication Specialist    | 8012  |
| Plan Manager             | 8013  |
| Detector Service         | 8014  |

---

## Specialists Overview

Each specialist agent is implemented as a separate FastAPI service, with its own domain logic and endpoints. For example:
- **Medication Specialist**: Drug recognition, dosage checking, OTC safety, prescription adherence, patient models, and medication data.
- **Privacy Specialist**: Handles privacy-related queries and controls.
- **Checklist, FollowUp, Human Intervention, Nutrition, Primary**: Each provides domain-specific conversational and decision support.

---

## Development & Contribution

Contributions are welcome! Please:
- Fork the repository and create a feature branch
- Submit issues for bugs, enhancements, or questions
- Open pull requests with clear descriptions and test coverage

---

## License

This project is licensed under the MIT License.

---

## Contact & Support

For questions, support, or collaboration, please contact the repository maintainer or open an issue.

---

## Notes

- This project is intended for research and development in medical AI. It is not a substitute for professional medical advice, diagnosis, or treatment.
- Ensure compliance with relevant data privacy and security regulations when deploying in production.
