
import uvicorn
import threading
import time
import sys
from typing import List, Dict

services: List[Dict] = [
    {"module": "api_gateway.main", "port": 8000, "name": "API Gateway"},
    {"module": "classifier.main", "port": 8001, "name": "Classifier"},
    {"module": "orchestrator.main", "port": 8002, "name": "Orchestrator"},
    {"module": "checkpoint.main", "port": 8003, "name": "Checkpoint"},
    {"module": "summary.main", "port": 8009, "name": "Summary Service"},
    {"module": "memory.main", "port": 8010, "name": "Memory Service", "delay": 2},
    {"module": "plan_manager.main", "port": 8013, "name": "Plan Manager"},
    {"module": "detector.main", "port": 8014, "name": "Detector Service"},
    #  Support agents services
    {"module": "specialists.primary.main", "port": 8004, "name": "Primary Specialist"},
    {"module": "specialists.nutrition.main", "port": 8005, "name": "Nutrition Specialist"},
    {"module": "specialists.human_intervention.main", "port": 8006, "name": "Human Intervention"},
    {"module": "specialists.checklist.main", "port": 8007, "name": "Checklist Specialist"},
    {"module": "specialists.followUp.main", "port": 8008, "name": "FollowUp Specialist"},
    {"module": "specialists.privacy.main", "port": 8011, "name": "Privacy Specialist"},
    {"module": "specialists.medication.main", "port": 8012, "name": "Medication Specialist"},
]

def run_service(module: str, port: int, name: str, delay: int = 0):
    """Run a FastAPI service using uvicorn"""
    time.sleep(delay)  # Add delay if specified
    print(f"Starting {name} on port {port}...")
    try:
        uvicorn.run(
            app=f"{module}:app",
            host="0.0.0.0",
            port=port,
            log_level="info",
            reload=False,
            workers=1
        )
    except Exception as e:
        print(f"Error in {name}: {str(e)}", file=sys.stderr)
        sys.exit(1)

def start_all_services():
    """Start all services in separate threads"""
    threads = []
    for service in services:
        thread = threading.Thread(
            target=run_service,
            args=(service["module"], service["port"], service["name"]),
            kwargs={"delay": service.get("delay", 0)},
            daemon=True
        )
        thread.start()
        threads.append(thread)
        time.sleep(0.5)  # Stagger service startups

    return threads

if __name__ == "__main__":
    print("Starting Medical AI Services...")
    threads = start_all_services()

    try:
        # Monitoring loop
        while True:
            time.sleep(5)
            for i, thread in enumerate(threads):
                if not thread.is_alive():
                    print(f"Critical: {services[i]['name']} has stopped", file=sys.stderr)
                    # Restart crashed service
                    new_thread = threading.Thread(
                        target=run_service,
                        args=(services[i]["module"], services[i]["port"], services[i]["name"]),
                        daemon=True
                    )
                    new_thread.start()
                    threads[i] = new_thread
    except KeyboardInterrupt:
        print("\nShutting down all services...")
        sys.exit(0)



