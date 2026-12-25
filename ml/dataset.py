from pathlib import Path
import pandas as pd
import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent

def create_perfect_demo_data(num_samples=500000):
    np.random.seed(42)
    print("[INFO] Generating High-Fidelity Synthetic S.M.A.R.T. Data...")
    
    # 1. Base wear and tear (Random Bit Flips)
    write_cycles = np.random.randint(0, 3500, num_samples)
    degradation = write_cycles / 3000.0
    
    # 2. Correlated physical errors
    reallocated_sectors = np.clip(np.random.poisson(degradation * 50), 0, 100)
    uncorrectable_errors = np.clip(np.random.poisson(degradation * 10), 0, 50)
    previous_corrections = np.clip(np.random.poisson(degradation * 100), 0, 500)
    
    # 3. Environment & Cross-talk (Retention & Neighbour Interference)
    retention_age = np.random.uniform(0, 200, num_samples)
    noise_level = np.clip(np.random.normal(0.1 + degradation * 0.3, 0.1, num_samples), 0, 1)
    total_reads = np.random.randint(1000, 1000000, num_samples)
    
    # 4. Health Score
    health_score = np.clip(1.0 - (degradation * 0.4 + (reallocated_sectors/100) * 0.6), 0, 1)
    
    # 5. Math logic to determine "Failure"
    risk = (degradation * 0.3 + (reallocated_sectors/100) * 0.4 + noise_level * 0.2 + (uncorrectable_errors/50) * 0.1)
    
    # Target variable: 1 if risk is high, 0 if healthy
    failure = (risk + np.random.normal(0, 0.1, num_samples) > 0.55).astype(int)
    
    df = pd.DataFrame({
        'write_cycles': write_cycles,
        'noise_level': noise_level,
        'retention_age': retention_age,
        'previous_corrections': previous_corrections,
        'reallocated_sectors': reallocated_sectors,
        'uncorrectable_errors': uncorrectable_errors,
        'total_reads': total_reads,
        'health_score': health_score,
        'failure': failure
    })
    
    out_path = ROOT_DIR / "data" / "training" / "processed_training_data.csv"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_path, index=False)
    print(f"[SUCCESS] Generated {num_samples} rows of perfect synthetic training data at {out_path}!")

if __name__ == "__main__":
    create_perfect_demo_data()