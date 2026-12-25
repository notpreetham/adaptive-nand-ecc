# --- FILENAME: app.py ---

import csv
import io
import json
import math
import os
import traceback
from flask import Flask, jsonify, render_template, request

# --- REAL PIPELINE INTEGRATION ---
from ml.predict import predict_risk
from ecc.ecc_service import ECCService

app = Flask(__name__)
# Instantiates the DNARepair engine and translation service
ecc_service = ECCService()


# =============================================================================
#  HELPER FUNCTIONS
# =============================================================================

def ensure_bytes(data):
    if data is None:
        return b""
    if isinstance(data, bytes):
        return data
    if isinstance(data, bytearray):
        return bytes(data)
    try:
        import numpy as np
        if isinstance(data, np.ndarray):
            if np.issubdtype(data.dtype, np.floating):
                # Hard-decision pack for BPSK float signals (e.g., LDPC: +1 -> 0, -1 -> 1)
                bits = (data < 0).astype("uint8")
                return np.packbits(bits).tobytes()
            return data.astype("uint8").tobytes()
    except Exception:
        pass
    return bytes(data)


def _parse_float(value):
    """Parse a finite float from string/number input, supporting scientific notation."""
    if value is None:
        return None
    try:
        result = float(str(value).strip())
    except (ValueError, TypeError):
        return None
    if not math.isfinite(result):
        return None
    return result


def hex_preview(data: bytes, limit: int = 256) -> str:
    return " ".join(f"{b:02X}" for b in data[:limit])


def text_preview(data: bytes, limit: int = 512) -> str:
    if not data:
        return ""
    try:
        return data[:limit].decode("utf-8", errors="replace")
    except Exception:
        return str(data[:limit])


def byte_diff_count(a: bytes, b: bytes) -> int:
    n = min(len(a), len(b))
    diff = sum(1 for i in range(n) if a[i] != b[i])
    diff += abs(len(a) - len(b))
    return diff


def bitstring(data: bytes) -> str:
    return "".join(f"{b:08b}" for b in data)


def tlc_table(data: bytes, max_symbols: int = 80) -> list:
    bits = bitstring(data)
    pad = (-len(bits)) % 3
    if pad:
        bits += "0" * pad

    rows = []
    total_symbols = len(bits) // 3
    show_symbols = min(total_symbols, max_symbols)

    for i in range(show_symbols):
        chunk = bits[i * 3: (i * 3) + 3]
        level = int(chunk, 2)
        rows.append({
            "symbol": i + 1,
            "bits": chunk,
            "level": level,
            "state": f"L{level}",
        })
    return rows


def qlc_table(data: bytes, max_symbols: int = 80) -> list:
    bits = bitstring(data)
    pad = (-len(bits)) % 4
    if pad:
        bits += "0" * pad

    rows = []
    total_symbols = len(bits) // 4
    show_symbols = min(total_symbols, max_symbols)

    for i in range(show_symbols):
        chunk = bits[i * 4: (i + 1) * 4]
        level = int(chunk, 2)
        rows.append({
            "cell": i + 1,
            "bits": chunk,
            "level": level,
        })
    return rows


def to_cell_states(data: bytes, arch: str):
    if not data:
        return ""
    binary = "".join(f"{b:08b}" for b in data)
    chunk_size = 3 if arch == "TLC" else 4
    chunks = [binary[i:i + chunk_size] for i in range(0, len(binary), chunk_size)]
    levels = [str(int(c, 2)) for c in chunks if len(c) == chunk_size]
    return " ".join(levels)[:90] + "..."


# =============================================================================
#  ROUTES
# =============================================================================

@app.route("/simulate", methods=["POST"])
def simulate():
    try:
        backup_data = None
        replicas = []

        if "file" in request.files:
            file = request.files["file"]
            architecture = request.form.get("architecture", "TLC").upper()
            corruption_type = request.form.get("corruption_type", "random_bit_flip")

            raw_data = file.read()
            if not raw_data:
                raw_data = b"RVCE Experiential Learning Project Baseline Data"

            if "backup_file" in request.files:
                bf = request.files["backup_file"]
                bf_bytes = bf.read()
                if bf_bytes:
                    backup_data = bf_bytes

            replica_files = request.files.getlist("replica_files")
            for rf in replica_files:
                rb = rf.read()
                if rb:
                    replicas.append(rb)

            state = {
                "architecture": architecture,
                "health_score": 0.95,
                "write_cycles": 200,
                "noise_level": 0.05,
                "retention_age": 5,
                "previous_corrections": 0,
                "reallocated_sectors": 0,
                "uncorrectable_errors": 0,
                "total_reads": 0,
            }

            if "health_metrics_file" in request.files:
                hm_file = request.files["health_metrics_file"]
                hm_bytes = hm_file.read()
                if hm_bytes:
                    hm_stream = io.StringIO(hm_bytes.decode("UTF8", errors="ignore"), newline=None)
                    hm_reader = list(csv.DictReader(hm_stream))
                    if hm_reader:
                        hm_row = hm_reader[0]
                        hm_metrics = {}
                        for k, v in hm_row.items():
                            parsed = _parse_float(v)
                            if parsed is not None:
                                hm_metrics[k] = parsed
                        state.update(hm_metrics)

        else:
            body = request.get_json(silent=True) or {}
            architecture = body.get("architecture", "TLC").upper()
            corruption_type = body.get("corruption_type", "random_bit_flip")
            raw_data = b"RVCE Experiential Learning Project Baseline Data"

            state = {
                "architecture": architecture,
                "health_score": 0.95,
                "write_cycles": 200,
                "noise_level": 0.05,
                "retention_age": 5,
                "previous_corrections": 0,
                "reallocated_sectors": 0,
                "uncorrectable_errors": 0,
                "total_reads": 0,
            }

        if corruption_type == "random_bit_flip":
            state["noise_level"] = state.get("noise_level", 0.05) + 0.02
        elif corruption_type == "neighbor_interference":
            state["noise_level"] = state.get("noise_level", 0.05) + 0.05
            state["write_cycles"] = state.get("write_cycles", 200) + 500
        elif corruption_type == "retention_corruption":
            state["retention_age"] = state.get("retention_age", 5) + 120.0
            state["health_score"] = max(0.0, state.get("health_score", 0.95) - 0.35)
        elif corruption_type == "burst_errors":
            state["noise_level"] = state.get("noise_level", 0.05) + 0.10

        # --- EXECUTE THE END-TO-END ECC SERVICE PIPELINE ---
        raw_ml_json = predict_risk(state, architecture)
        ml_data = json.loads(raw_ml_json)

        if "error" in ml_data:
            risk_val = 0.55
            ai_recommendation = "Excision Repair"
        else:
            risk_val = float(ml_data.get("risk_score", 0.5))
            ai_recommendation = ml_data.get("recommendation", "Hamming")

        strategy_map = {
            "Proofreading": "mismatch",
            "Hamming": "mismatch",
            "Excision Repair": "excision",
            "LDPC / Reed-Solomon": "rs",
            "Homologous Recombination": "homologous",
            "Migrate Block": "apoptosis",
        }
        strategy = strategy_map.get(ai_recommendation, "mismatch")

        err_mode_map = {
            "random_bit_flip": "bit_flips",
            "burst_errors": "burst",
            "retention_corruption": "retention",
            "neighbor_interference": "neighbor",
        }
        err_mode = err_mode_map.get(corruption_type, "none")

        hex_raw_preview = hex_preview(raw_data, 48)

        # Encode Data (keep native type for LDPC float signals)
        encoded_data, meta = ecc_service.encode_for_strategy(raw_data, strategy)
        encoded_bytes = ensure_bytes(encoded_data)
        hex_enc_preview = hex_preview(encoded_bytes, 48) if encoded_bytes else "ERROR"
        cell_states = to_cell_states(encoded_bytes, architecture)

        # Inject Physical Noise
        corrupted_data = ecc_service.inject_error(encoded_data, err_mode)
        corrupted_bytes = ensure_bytes(corrupted_data)
        hex_cor_preview = hex_preview(corrupted_bytes, 48) if corrupted_bytes else "ERROR"

        # Repair
        repaired_data = ecc_service.repair(
            corrupted_data=corrupted_data,
            strategy=strategy,
            metadata=meta,
            backup_data=backup_data,
            replicas=replicas if replicas else None,
        )

        if ecc_service.engine:
            ecc_service.engine.clear_logs()

        repaired_data = ensure_bytes(repaired_data)
        hex_rep_preview = hex_preview(repaired_data, 48) if repaired_data else "FAILED"

        # Build Metrics & True Recovery Percentages
        orig_bytes = len(raw_data)
        corr_bytes = len(corrupted_bytes)
        rep_bytes = len(repaired_data)

        diff_count = byte_diff_count(encoded_bytes if encoded_bytes else raw_data, corrupted_bytes)
        unrecovered_bytes = byte_diff_count(raw_data, repaired_data)

        fixed_bytes = max(0, diff_count - unrecovered_bytes)
        if diff_count > 0:
            recovery_rate = (fixed_bytes / diff_count) * 100.0
        else:
            recovery_rate = 100.0 if unrecovered_bytes == 0 else 0.0

        intact_bytes = max(0, orig_bytes - unrecovered_bytes)
        overall_accuracy = (intact_bytes / orig_bytes * 100.0) if orig_bytes > 0 else 100.0
        success_rate = round(recovery_rate / 100.0, 4)

        bits_per_cell = 3 if architecture == "TLC" else 4
        encoded_bit_len = orig_bytes * 8
        cells_used = (encoded_bit_len + bits_per_cell - 1) // bits_per_cell

        result = {
            "risk_score": risk_val,
            "confidence": 0.94,
            "error_type": corruption_type,
            "affected_blocks": max(1, int(risk_val * 30)),
            "architecture": architecture,
            "repair_action": ai_recommendation,
            "critical": risk_val > 0.70,
            "recovery_success": success_rate,
            "hex_raw": hex_raw_preview,
            "hex_encoded": hex_enc_preview,
            "cell_states": cell_states,
            "hex_corrupted": hex_cor_preview,
            "hex_repaired": hex_rep_preview,
            "metrics": {
                "original_bytes": orig_bytes,
                "corrupted_bytes": corr_bytes,
                "repaired_bytes": rep_bytes,
                "byte_diffs": diff_count,
                "cells_used": cells_used,
                "unrecovered_bytes": unrecovered_bytes,
                "recovery_rate": recovery_rate,
                "overall_accuracy": overall_accuracy,
            },
            "hex_previews": {
                "original": hex_preview(raw_data, 128),
                "corrupted": hex_preview(corrupted_bytes, 128),
                "repaired": hex_preview(repaired_data, 128),
            },
            "text_previews": {
                "original": text_preview(raw_data, 512),
                "corrupted": text_preview(corrupted_bytes, 512),
                "repaired": text_preview(repaired_data, 512),
            },
            "tlc_tables": {
                "original": tlc_table(raw_data, max_symbols=60),
                "repaired": tlc_table(repaired_data, max_symbols=60),
            },
            "qlc_tables": {
                "original": qlc_table(raw_data, max_symbols=60),
                "repaired": qlc_table(repaired_data, max_symbols=60),
            },
        }

        return jsonify(result), 200

    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/")
def index():
    return render_template("index.html")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=os.getenv("FLASK_DEBUG", "false").lower() == "true")
