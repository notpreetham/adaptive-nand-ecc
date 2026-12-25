from pathlib import Path
import pandas as pd
import joblib
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report

def train_model():
    root_dir = Path(__file__).resolve().parent.parent
    csv_path = root_dir / "data" / "training" / "processed_training_data.csv"
    models_dir = root_dir / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    model_path = models_dir / "tlc_rf_model.pkl"
    scaler_path = models_dir / "tlc_scaler.pkl"

    print("[INFO] Loading balanced Alibaba data...")
    try:
        df = pd.read_csv(csv_path)
    except FileNotFoundError:
        print(f"[ERROR] {csv_path} not found. Run 'python -m ml.dataset' first!")
        return

    X = df.drop(columns=['failure'])
    y = df['failure']

    print(f"[INFO] Scaling features...")
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    # --- THE MAGIC TRICK: THE SPLIT ---
    # We lock 20% of the data away in the "test" vault (test_size=0.2)
    print("[INFO] Splitting data: 80% Training / 20% Testing...")
    X_train, X_test, y_train, y_test = train_test_split(X_scaled, y, test_size=0.2, random_state=42)

    # Train the model ONLY on the 80% (X_train and y_train)
    print(f"[INFO] Training Random Forest on {len(X_train)} rows using all CPU threads...")
    rf_model = RandomForestClassifier(n_estimators=100, max_depth=10, random_state=42, n_jobs=-1)
    rf_model.fit(X_train, y_train)

    # --- THE EXAM ---
    # Force the AI to predict the 20% it has never seen, and print its grades
    print("\n[INFO] --- AI REPORT CARD (Tested on unseen data) ---")
    predictions = rf_model.predict(X_test)
    print(classification_report(y_test, predictions))
    print("----------------------------------------------------\n")

    # Export the AI brain
    joblib.dump(rf_model, model_path)
    joblib.dump(scaler, scaler_path)
    
    print(f"[SUCCESS] Model trained! Saved {model_path.name} and {scaler_path.name}.")

if __name__ == "__main__":
    train_model()