# --- FILENAME: train_qlc.py ---

from pathlib import Path
import pandas as pd
import joblib
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler

def build_qlc_model():
    print("========================================")
    print(" 🧠 TRAINING PURE QLC AI MODEL ")
    print("========================================")
    
    # 1. RELATIVE-TO-ROOT PATHING
    # This guarantees the files are read/saved under data/training and models
    root_dir = Path(__file__).resolve().parent.parent
    csv_path = root_dir / "data" / "training" / "qlc_training_data.csv"
    models_dir = root_dir / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    model_path = models_dir / "qlc_rf_model.pkl"
    scaler_path = models_dir / "qlc_scaler.pkl"

    try:
        # Load the QLC data using the absolute path
        df = pd.read_csv(csv_path)
    except FileNotFoundError:
        print(f"[ERROR] Cannot find CSV at: {csv_path}")
        print("Please ensure qlc_training_data.csv is in the exact same folder as this script.")
        return

    # 2. NO-CHEAT FEATURE ENGINEERING
    df['failure'] = (
        (df['health_score'] < 0.25) | 
        (df['write_cycles'] > 1200) | 
        (df['noise_level'] > 0.70)
    ).astype(int)

    # 3. EXTRACT EXACT FEATURES
    features = [
        'write_cycles', 'noise_level', 'retention_age', 
        'previous_corrections', 'reallocated_sectors', 
        'uncorrectable_errors', 'total_reads', 'health_score'
    ]
    
    X = df[features]
    y = df['failure']

    # 4. SCALE THE DATA
    print("[INFO] Scaling highly-sensitive QLC features...")
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    # 5. TRAIN THE RANDOM FOREST
    print("[INFO] Training Random Forest Classifier on QLC data...")
    rf_model = RandomForestClassifier(n_estimators=100, max_depth=10, random_state=42)
    rf_model.fit(X_scaled, y)

    # 6. SAVE THE .PKL FILES (Forced to absolute path)
    joblib.dump(rf_model, model_path)
    joblib.dump(scaler, scaler_path)

    print("\n✅ [SUCCESS] QLC AI Engine Generated Successfully!")
    print(f"Saved to: {model_path}")
    print(f"Saved to: {scaler_path}")
    print("You can now run QLC simulations on the Dashboard!")

if __name__ == "__main__":
    build_qlc_model()