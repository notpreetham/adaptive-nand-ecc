# --- FILENAME: predict.py ---
import json
from functools import lru_cache
from pathlib import Path
import joblib
import traceback
from ml.features import extract_and_normalize

ROOT_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT_DIR / "models"


@lru_cache(maxsize=8)
def _load_model_and_scaler(arch: str):
    """Load and cache the RF model and scaler for a given NAND architecture."""
    model_path = MODELS_DIR / f"{arch}_rf_model.pkl"
    scaler_path = MODELS_DIR / f"{arch}_scaler.pkl"

    if not model_path.exists():
        raise FileNotFoundError(f"Missing file: {model_path}")
    if not scaler_path.exists():
        raise FileNotFoundError(f"Missing file: {scaler_path}")

    return joblib.load(model_path), joblib.load(scaler_path)

def recommend_action(risk_score):
    # Pure probability thresholds
    if risk_score <= 0.15: return "Proofreading"
    elif risk_score <= 0.30: return "Hamming"
    elif risk_score <= 0.50: return "Excision Repair"
    elif risk_score <= 0.70: return "LDPC / Reed-Solomon"
    elif risk_score <= 0.85: return "Homologous Recombination"
    else: return "Migrate Block"

def predict_risk(state, architecture="TLC"):
    arch = architecture.lower()

    try:
        # 1. Load Model & Scaler (cached at module level)
        model, scaler = _load_model_and_scaler(arch)

        # 2. PRE-PROCESS
        X_input = extract_and_normalize(state, scaler)
        
        # 3. PURE MACHINE LEARNING PREDICTION (No Cheating)
        probs = model.predict_proba(X_input)[0]
        risk_score = float(probs[1]) 

        # 4. RECOMMENDATION ROUTING
        action = recommend_action(risk_score)

        return json.dumps({
            "risk_score": round(risk_score, 4),
            "recommendation": action
        })

    except Exception as e:
        # The crash logger that caught the missing QLC file!
        print("\n" + "="*50)
        print("🚨 AI PIPELINE CRASH DETECTED 🚨")
        traceback.print_exc()
        print("="*50 + "\n")
        
        return json.dumps({
            "risk_score": 0.99,
            "recommendation": f"CRASH: {str(e)}"
        })