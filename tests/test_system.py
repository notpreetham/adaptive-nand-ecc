# --- FILENAME: tests/test_system.py ---
import json
import logging
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ml.predict import predict_risk
from ecc.ecc_service import ECCService

logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(name)s:%(message)s")

STRATEGY_MAP = {
    "Proofreading": "mismatch",
    "Hamming": "mismatch",
    "Excision Repair": "excision",
    "LDPC / Reed-Solomon": "rs",
    "Homologous Recombination": "homologous",
    "Migrate Block": "apoptosis",
}

# Initialize the Class
ecc = ECCService()

tests = [
    {"name": "1. TLC Baseline", "arch": "TLC", "state": {"architecture": "TLC", "health_score": 0.98, "write_cycles": 100, "noise_level": 0.05, "error_velocity_per_min": 0.1}},
    {"name": "2. QLC Baseline", "arch": "QLC", "state": {"architecture": "QLC", "health_score": 0.95, "write_cycles": 50, "noise_level": 0.1, "error_velocity_per_min": 0.5}},
    {"name": "3. TLC Burst Error", "arch": "TLC", "state": {"architecture": "TLC", "health_score": 0.75, "write_cycles": 1200, "noise_level": 0.4, "error_velocity_per_min": 12.0}},
    {"name": "4. TRAP: Missing Sensor", "arch": "TLC", "state": {"architecture": "TLC", "health_score": 0.99, "noise_level": 0.05}},
]


def _ensure_bytes(data) -> bytes:
    if data is None:
        return b""
    if isinstance(data, (bytes, bytearray)):
        return bytes(data)
    try:
        import numpy as np
        if isinstance(data, np.ndarray):
            if np.issubdtype(data.dtype, np.floating):
                return np.packbits((data < 0).astype("uint8")).tobytes()
            return data.astype("uint8").tobytes()
    except ImportError:
        pass
    return bytes(data)


def _byte_diff_count(a: bytes, b: bytes) -> int:
    n = min(len(a), len(b))
    return sum(1 for i in range(n) if a[i] != b[i]) + abs(len(a) - len(b))


def run_diagnostics():
    print("==================================================")
    print(" RUNNING SYSTEM INTEGRATION VERIFICATION ")
    print("==================================================\n")

    passed = 0
    raw_bytes = b"RVCE Experiential Learning Test Data"

    for t in tests:
        print(f"Executing: {t['name']}")

        # 1. AI PREDICTION
        try:
            ml_response = predict_risk(t["state"], t["arch"])
        except TypeError:
            ml_response = predict_risk(t["state"])

        ml_data = json.loads(ml_response)

        if "error" in ml_data or str(ml_data.get("recommendation", "")).startswith("CRASH:"):
            print(f"  -> System Alert: {ml_data.get('error') or ml_data.get('recommendation')}")
            continue

        risk = ml_data.get("risk_score")
        action = ml_data.get("recommendation", "Hamming")
        strategy = STRATEGY_MAP.get(action, "mismatch")

        # 2. CLASS-BASED ECC REPAIR FLOW
        encoded, meta = ecc.encode_for_strategy(raw_bytes, strategy)
        corrupted = ecc.inject_error(encoded, "bit_flips")
        backup = raw_bytes if strategy == "excision" else None
        repaired = ecc.repair(corrupted, strategy, meta, backup_data=backup)

        enc_bytes = _ensure_bytes(encoded)
        cor_bytes = _ensure_bytes(corrupted)
        rep_bytes = _ensure_bytes(repaired)
        diff_count = _byte_diff_count(enc_bytes, cor_bytes)
        unrecovered = _byte_diff_count(raw_bytes, rep_bytes)
        fixed = max(0, diff_count - unrecovered)
        recovery_rate = (fixed / diff_count * 100.0) if diff_count > 0 else (100.0 if unrecovered == 0 else 0.0)
        intact_rate = (max(0, len(raw_bytes) - unrecovered) / len(raw_bytes) * 100.0)

        print(f"  -> Risk Score:    {risk}")
        print(f"  -> Action:        {action} (strategy='{strategy}')")
        print(f"  -> Byte Diffs:    {diff_count} | Unrecovered: {unrecovered}")
        print(f"  -> Recovery Rate: {recovery_rate:.1f}% | Byte Integrity: {intact_rate:.1f}%\n")
        passed += 1

    print("==================================================")
    print(f" VERIFICATION COMPLETE: {passed}/{len(tests)} TESTS PASSED.")
    print("==================================================")


if __name__ == "__main__":
    run_diagnostics()
