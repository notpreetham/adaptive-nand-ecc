"""
QLC Training Dataset Generator
Simulates the highly sensitive voltage margins and shorter lifespans of Quad-Level Cell NAND.
"""

import csv
from pathlib import Path
import random

ROOT_DIR = Path(__file__).resolve().parent.parent

def generate_qlc_data(num_samples=5000):
    data = []
    error_types = ["random_bit_flip", "retention_corruption", "neighbor_interference", "burst_errors"]
    
    for i in range(num_samples):
        # Pick a random error type for this row
        corruption = random.choice(error_types)
        
        # 1. BASELINE: QLC degrades much faster than TLC
        # Max realistic cycles for QLC is ~1200 - 1500
        write_cycles = random.randint(10, 1500) 
        
        # Baseline health drops much faster relative to write cycles
        health_score = max(0.01, 1.0 - (write_cycles / 1500.0) * random.uniform(0.8, 1.2))
        
        # 2. APPLY ERROR PHYSICS
        if corruption == "random_bit_flip":
            # Even "healthy" QLC has high baseline noise
            noise_level = random.uniform(0.1, 0.3)
            error_velocity = random.uniform(0.5, 2.0)
            retention_age = random.uniform(1.0, 30.0)
            
        elif corruption == "retention_corruption":
            # Voltage leaks extremely fast in QLC cells
            noise_level = random.uniform(0.4, 0.7)
            error_velocity = random.uniform(2.0, 6.0)
            retention_age = random.uniform(100.0, 400.0)
            
        elif corruption == "neighbor_interference":
            # 16 voltage states mean massive cross-talk
            noise_level = random.uniform(0.6, 0.95)
            error_velocity = random.uniform(5.0, 12.0)
            retention_age = random.uniform(10.0, 100.0)
            # Force lower health
            health_score = min(health_score, random.uniform(0.2, 0.5))
            
        elif corruption == "burst_errors":
            # Catastrophic failure
            noise_level = random.uniform(0.8, 1.0)
            error_velocity = random.uniform(30.0, 60.0) # Massive spike
            retention_age = random.uniform(10.0, 50.0)
            health_score = random.uniform(0.01, 0.15)
            
        # Reallocated sectors scale aggressively as the drive ages
        reallocated = int((1.0 - health_score) * random.randint(10, 150))
        prev_corrections = int((1.0 - health_score) * random.randint(100, 5000))
        uncorrectable = random.randint(5, 50) if corruption == "burst_errors" else 0
        reads = random.randint(10000, 1000000)

        # Append row
        data.append({
            "disk_id": f"NAND-QLC-{str(i).zfill(4)}",
            "architecture": "QLC",
            "health_score": round(health_score, 3),
            "write_cycles": write_cycles,
            "reallocated_sectors": reallocated,
            "retention_age": round(retention_age, 1),
            "previous_corrections": prev_corrections,
            "noise_level": round(noise_level, 3),
            "error_velocity_per_min": round(error_velocity, 1),
            "uncorrectable_errors": uncorrectable,
            "total_reads": reads,
            "corruption_type": corruption
        })
        
    return data

def export_to_csv(filename=None, num_samples=5000):
    data = generate_qlc_data(num_samples)
    keys = data[0].keys()
    out_path = Path(filename) if filename else (ROOT_DIR / "data" / "training" / "qlc_training_data.csv")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with open(out_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=keys)
        writer.writeheader()
        writer.writerows(data)

    print(f"[SUCCESS] Generated {num_samples} rows of QLC telemetry in {out_path}")

if __name__ == "__main__":
    export_to_csv()