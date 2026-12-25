# --- FILENAME: features.py ---

import warnings
import numpy as np

def extract_and_normalize(state, scaler=None):
    """
    Extracts features and forces them into a pure NumPy array.
    This bypasses Pandas completely, preventing Scikit-Learn from 
    crashing due to DataFrame column name mismatches.
    """
    # Suppress the annoying Scikit-Learn warning about missing feature names
    warnings.filterwarnings("ignore", category=UserWarning)
    
    features = [
        float(state.get('write_cycles', state.get('cycles', 0.0))),
        float(state.get('noise_level', state.get('error_rate', 0.0))),
        float(state.get('retention_age', 0.0)),
        float(state.get('previous_corrections', 0.0)),
        float(state.get('reallocated_sectors', 0.0)),
        float(state.get('uncorrectable_errors', 0.0)),
        float(state.get('total_reads', state.get('reads', 0.0))),
        float(state.get('health_score', state.get('health', 1.0)))
    ]
    
    # Force into a 2D NumPy array
    features_array = np.array(features).reshape(1, -1)
    
    if scaler is not None:
        return scaler.transform(features_array)
        
    return features_array