import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ml.predict import predict_risk

# 1. DEAD SENSOR TRAP: The 'write_cycles' sensor wire broke (key is missing)
dead_sensor_drive = {
    "health_score": 0.99,
    "architecture": "TLC",
    # "write_cycles": 12, <-- MISSING!
    "reallocated_sectors": 0,
    "noise_level": 0.05
}

# 2. AMNESIA TRAP: The drive looks healthy overall, but errors are spiking rapidly right now
spiking_drive = {
    "health_score": 0.85,
    "architecture": "TLC",
    "write_cycles": 400,
    "reallocated_sectors": 5,
    "uncorrectable_errors": 20,
    "error_velocity_per_min": 25.0, # <-- Sudden massive spike
    "noise_level": 0.10
}

# 3. CONTAMINATION TRAP: Storage Core accidentally routed QLC data here
wrong_architecture_drive = {
    "health_score": 0.90,
    "architecture": "QLC", # <-- Wrong architecture!
    "write_cycles": 100,
    "reallocated_sectors": 0
}

def run_tests():
    print("\n--- 1. DEAD SENSOR TEST ---")
    print(json.dumps(json.loads(predict_risk(dead_sensor_drive, "TLC")), indent=2))
    
    print("\n--- 2. SUDDEN ERROR SPIKE TEST ---")
    print(json.dumps(json.loads(predict_risk(spiking_drive, "TLC")), indent=2))

    print("\n--- 3. ARCHITECTURE MISMATCH TEST ---")
    print(json.dumps(json.loads(predict_risk(wrong_architecture_drive, "TLC")), indent=2))

if __name__ == "__main__":
    run_tests()