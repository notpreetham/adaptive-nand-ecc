# --- FILENAME: app.py ---

import random
import traceback
import json
import io
import csv
import math
import os
import pandas as pd
from flask import Flask, jsonify, request

# --- REAL PIPELINE INTEGRATION ---
from predict import predict_risk
from ecc_service import ECCService

app = Flask(__name__)
# Instantiates your real DNARepair engine and translation service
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
#  SIMULATE ROUTE 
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

        # --- 2. EXECUTE THE END-TO-END ECC SERVICE PIPELINE ---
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

        # B. Encode Data (keep native type for LDPC float signals)
        encoded_data, meta = ecc_service.encode_for_strategy(raw_data, strategy)
        encoded_bytes = ensure_bytes(encoded_data)
        hex_enc_preview = hex_preview(encoded_bytes, 48) if encoded_bytes else "ERROR"
        cell_states = to_cell_states(encoded_bytes, architecture)

        # C. Inject Physical Noise
        corrupted_data = ecc_service.inject_error(encoded_data, err_mode)
        corrupted_bytes = ensure_bytes(corrupted_data)
        hex_cor_preview = hex_preview(corrupted_bytes, 48) if corrupted_bytes else "ERROR"

        # D. Repair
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

        # 4. BUILD METRICS & TRUE RECOVERY PERCENTAGES
        orig_bytes = len(raw_data)
        corr_bytes = len(corrupted_bytes)
        rep_bytes = len(repaired_data)
        
        diff_count = byte_diff_count(encoded_bytes if encoded_bytes else raw_data, corrupted_bytes)
        unrecovered_bytes = byte_diff_count(raw_data, repaired_data)
        
        # Calculate true ECC Recovery Rate (0-100%) and normalized score (0.0-1.0)
        fixed_bytes = max(0, diff_count - unrecovered_bytes)
        if diff_count > 0:
            recovery_rate = (fixed_bytes / diff_count) * 100.0
        else:
            recovery_rate = 100.0 if unrecovered_bytes == 0 else 0.0
        
        # Calculate Overall Accuracy
        intact_bytes = max(0, orig_bytes - unrecovered_bytes)
        overall_accuracy = (intact_bytes / orig_bytes * 100.0) if orig_bytes > 0 else 100.0
        success_rate = round(recovery_rate / 100.0, 4)
        
        bits_per_cell = 3 if architecture == "TLC" else 4
        encoded_bit_len = orig_bytes * 8
        cells_used = (encoded_bit_len + bits_per_cell - 1) // bits_per_cell

        tlc_original = tlc_table(raw_data, max_symbols=60)
        tlc_repaired = tlc_table(repaired_data, max_symbols=60)
        qlc_original = qlc_table(raw_data, max_symbols=60)
        qlc_repaired = qlc_table(repaired_data, max_symbols=60)

        hex_full_original = hex_preview(raw_data, 128)
        hex_full_corrupted = hex_preview(corrupted_bytes, 128)
        hex_full_repaired = hex_preview(repaired_data, 128)

        text_full_original = text_preview(raw_data, 512)
        text_full_corrupted = text_preview(corrupted_bytes, 512)
        text_full_repaired = text_preview(repaired_data, 512)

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
                "overall_accuracy": overall_accuracy
            },
            "hex_previews": {
                "original": hex_full_original,
                "corrupted": hex_full_corrupted,
                "repaired": hex_full_repaired,
            },
            "text_previews": {
                "original": text_full_original,
                "corrupted": text_full_corrupted,
                "repaired": text_full_repaired,
            },
            "tlc_tables": {
                "original": tlc_original,
                "repaired": tlc_repaired,
            },
            "qlc_tables": {
                "original": qlc_original,
                "repaired": qlc_repaired,
            },
        }

        return jsonify(result), 200

    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/")
def index():
    return HTML_CONTENT, 200, {"Content-Type": "text/html; charset=utf-8"}


# =============================================================================
#  EMBEDDED FRONTEND 
# =============================================================================
HTML_CONTENT = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>AI Error-Correcting Storage - DNA Repair System</title>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Serif+Display:ital@0;1&family=DM+Mono:wght@300;400;500&family=DM+Sans:ital,opsz,wght@0,9..40,300;0,9..40,400;0,9..40,500;0,9..40,600;1,9..40,300&display=swap');
    
    :root {
      --bg:            #f0f2f5;
      --surface:       #ffffff;
      --surface-2:     #f7f8fa;
      --border:        #e1e5eb;
      --border-2:      #cdd3db;
      --text-primary:  #1e2a38;
      --text-secondary:#4a5568;
      --text-muted:    #8795a8;
      --accent:        #3b72b8;
      --accent-light:  #eaf1fb;
      --accent-mid:    #5a8fd4;
      --accent-dark:   #2a5490;
      --tlc:           #2e7d6f;
      --tlc-light:     #e6f4f2;
      --tlc-mid:       #4aab98;
      --qlc:           #7b4fa6;
      --qlc-light:     #f2ecfa;
      --qlc-mid:       #a07bc8;
      --risk-low:      #2e7d6f;
      --risk-mid:      #b87c2a;
      --risk-high:     #c0392b;
      --shadow-sm:     0 1px 3px rgba(30,42,56,.07), 0 1px 2px rgba(30,42,56,.04);
      --shadow-md:     0 4px 12px rgba(30,42,56,.09), 0 2px 4px rgba(30,42,56,.05);
      --shadow-lg:     0 12px 32px rgba(30,42,56,.12), 0 4px 8px rgba(30,42,56,.06);
      --radius:        10px;
      --radius-lg:     16px;
      --ff-display:    'DM Serif Display', Georgia, serif;
      --ff-body:       'DM Sans', system-ui, sans-serif;
      --ff-mono:       'DM Mono', 'Courier New', monospace;
    }

    *, *::before, *::after {
      box-sizing: border-box;
      margin: 0;
      padding: 0;
    }

    html, body {
      width: 100vw;
      height: 100vh;
      overflow: hidden;
      font-family: var(--ff-body);
      background: var(--bg);
      color: var(--text-primary);
      font-size: 15px;
      line-height: 1.6;
    }

    .section {
      position: fixed;
      inset: 0;
      width: 100vw;
      height: 100vh;
      overflow-y: auto;
      overflow-x: hidden;
      opacity: 0;
      pointer-events: none;
      transition: opacity .35s ease;
      background: var(--bg);
    }

    #landing { opacity: 1; pointer-events: all; }
    body:has(#tlc:target) #landing, body:has(#qlc:target) #landing { opacity: 0; pointer-events: none; }
    body:has(#tlc:target) #qlc { opacity: 0; pointer-events: none; }
    body:has(#qlc:target) #tlc { opacity: 0; pointer-events: none; }
    body:has(#tlc:target) #tlc { opacity: 1; pointer-events: all; }
    body:has(#qlc:target) #qlc { opacity: 1; pointer-events: all; }

    #landing { display: flex; flex-direction: column; min-height: 100vh; }
    
    .landing-header { padding: 52px 60px 36px; flex-shrink: 0; }
    
    .project-eyebrow {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      font-family: var(--ff-mono);
      font-size: 11px;
      font-weight: 500;
      letter-spacing: .12em;
      text-transform: uppercase;
      color: var(--accent);
      background: var(--accent-light);
      border: 1px solid rgba(59,114,184,.18);
      border-radius: 100px;
      padding: 5px 14px;
      margin-bottom: 28px;
    }
    .project-eyebrow::before {
      content: '';
      width: 6px;
      height: 6px;
      border-radius: 50%;
      background: var(--accent);
      flex-shrink: 0;
    }
    
    .project-title {
      font-family: var(--ff-display);
      font-size: clamp(26px, 3.2vw, 46px);
      font-weight: 400;
      line-height: 1.18;
      color: var(--text-primary);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      letter-spacing: -.02em;
      max-width: 100%;
    }
    .project-title em { font-style: italic; color: var(--accent-mid); }
    
    .landing-subtitle {
      margin-top: 14px;
      font-size: 16px;
      font-weight: 300;
      color: var(--text-secondary);
      letter-spacing: .01em;
    }
    
    .landing-body {
      flex: 1;
      display: grid;
      grid-template-columns: 1fr 1fr;
      grid-template-rows: auto 1fr;
      gap: 24px;
      padding: 0 60px 52px;
      align-content: start;
    }
    
    .context-box {
      grid-column: 1 / -1;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius-lg);
      padding: 28px 32px;
      box-shadow: var(--shadow-sm);
      display: grid;
      grid-template-columns: auto 1fr;
      gap: 20px 24px;
      align-items: start;
    }
    .context-icon {
      width: 44px;
      height: 44px;
      border-radius: 10px;
      background: linear-gradient(135deg, var(--accent-light), #dbeafe);
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 20px;
      flex-shrink: 0;
      border: 1px solid rgba(59,114,184,.15);
    }
    .context-headline {
      font-family: var(--ff-display);
      font-size: 17px;
      color: var(--text-primary);
      margin-bottom: 6px;
    }
    .context-body {
      font-size: 13.5px;
      color: var(--text-secondary);
      line-height: 1.7;
    }
    
    .arch-card {
      background: var(--surface);
      border: 1.5px solid var(--border);
      border-radius: var(--radius-lg);
      padding: 36px 32px 32px;
      box-shadow: var(--shadow-sm);
      display: flex;
      flex-direction: column;
      gap: 16px;
      text-decoration: none;
      color: inherit;
      transition: box-shadow .22s ease, border-color .22s ease, transform .22s ease;
      position: relative;
      overflow: hidden;
    }
    .arch-card::before {
      content: '';
      position: absolute;
      top: 0;
      left: 0;
      right: 0;
      height: 3px;
      border-radius: var(--radius-lg) var(--radius-lg) 0 0;
    }
    .arch-card:hover {
      box-shadow: var(--shadow-lg);
      transform: translateY(-2px);
    }
    .arch-card-tlc::before { background: linear-gradient(90deg, var(--tlc), var(--tlc-mid)); }
    .arch-card-qlc::before { background: linear-gradient(90deg, var(--qlc), var(--qlc-mid)); }
    .arch-card-tlc:hover { border-color: rgba(46,125,111,.4); }
    .arch-card-qlc:hover { border-color: rgba(123,79,166,.4); }
    
    .arch-badge {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-family: var(--ff-mono);
      font-size: 11px;
      font-weight: 500;
      letter-spacing: .1em;
      text-transform: uppercase;
      padding: 5px 12px;
      border-radius: 100px;
    }
    .arch-badge-tlc { background: var(--tlc-light); color: var(--tlc); border: 1px solid rgba(46,125,111,.2); }
    .arch-badge-qlc { background: var(--qlc-light); color: var(--qlc); border: 1px solid rgba(123,79,166,.2); }
    
    .arch-card-title {
      font-family: var(--ff-display);
      font-size: 22px;
      color: var(--text-primary);
      line-height: 1.25;
    }
    .arch-card-desc {
      font-size: 13px;
      color: var(--text-secondary);
      line-height: 1.65;
      flex: 1;
    }
    .arch-cta {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-top: 4px;
      padding-top: 18px;
      border-top: 1px solid var(--border);
    }
    .arch-cta-text { font-size: 13.5px; font-weight: 500; }
    .arch-cta-arrow {
      width: 32px;
      height: 32px;
      border-radius: 50%;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 16px;
      transition: transform .2s;
    }
    .arch-card:hover .arch-cta-arrow { transform: translateX(4px); }
    .arch-card-tlc .arch-cta-text { color: var(--tlc); }
    .arch-card-tlc .arch-cta-arrow { background: var(--tlc-light); color: var(--tlc); }
    .arch-card-qlc .arch-cta-text { color: var(--qlc); }
    .arch-card-qlc .arch-cta-arrow { background: var(--qlc-light); color: var(--qlc); }

    /* DASHBOARD SHELL */
    .dash-shell {
      display: flex;
      flex-direction: column;
      min-height: 100vh;
    }
    .dash-topbar {
      display: flex;
      align-items: center;
      gap: 20px;
      padding: 16px 28px;
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      flex-shrink: 0;
      position: sticky;
      top: 0;
      z-index: 10;
      box-shadow: var(--shadow-sm);
    }
    .back-link {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 13px;
      font-weight: 500;
      text-decoration: none;
      color: var(--text-secondary);
      padding: 6px 12px;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: var(--surface-2);
      transition: background .18s, color .18s, border-color .18s;
    }
    .back-link:hover {
      background: var(--accent-light);
      color: var(--accent);
      border-color: rgba(59,114,184,.3);
    }
    .topbar-divider {
      width: 1px;
      height: 22px;
      background: var(--border);
      flex-shrink: 0;
    }
    .topbar-title {
      font-family: var(--ff-display);
      font-size: 17px;
      color: var(--text-primary);
    }
    .topbar-badge {
      font-family: var(--ff-mono);
      font-size: 10.5px;
      font-weight: 500;
      letter-spacing: .1em;
      text-transform: uppercase;
      padding: 4px 10px;
      border-radius: 100px;
    }
    .topbar-badge-tlc { background: var(--tlc-light); color: var(--tlc); border: 1px solid rgba(46,125,111,.2); }
    .topbar-badge-qlc { background: var(--qlc-light); color: var(--qlc); border: 1px solid rgba(123,79,166,.2); }
    
    .topbar-status {
      margin-left: auto;
      display: flex;
      align-items: center;
      gap: 6px;
      font-family: var(--ff-mono);
      font-size: 11px;
      color: var(--text-muted);
    }
    .status-dot {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: #4caf7d;
      box-shadow: 0 0 0 2px rgba(76,175,125,.2);
    }

    /* MAIN GRID */
    .dash-grid {
      display: grid;
      grid-template-columns: 310px 1fr 1fr;
      gap: 18px;
      padding: 18px;
      flex: 1;
      min-height: 0;
    }

    .panel {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius-lg);
      box-shadow: var(--shadow-sm);
      display: flex;
      flex-direction: column;
      overflow: hidden;
    }
    .panel-header {
      padding: 14px 18px;
      border-bottom: 1px solid var(--border);
      display: flex;
      align-items: center;
      gap: 10px;
      flex-shrink: 0;
    }
    .panel-icon {
      width: 30px;
      height: 30px;
      border-radius: 8px;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 14px;
      flex-shrink: 0;
    }
    .panel-title {
      font-size: 13px;
      font-weight: 600;
      color: var(--text-primary);
      letter-spacing: .01em;
    }
    .panel-tag {
      margin-left: auto;
      font-family: var(--ff-mono);
      font-size: 10px;
      text-transform: uppercase;
      letter-spacing: .1em;
      color: var(--text-muted);
    }
    .panel-body {
      flex: 1;
      padding: 18px;
      overflow-y: auto;
    }

    .controls-panel { grid-row: 1 / span 6; }

    /* FORM ELEMENTS */
    .form-group { margin-bottom: 18px; }
    .form-label {
      display: block;
      font-size: 11px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: .09em;
      color: var(--text-muted);
      margin-bottom: 7px;
    }
    .file-upload-area {
      border: 2px dashed var(--border-2);
      border-radius: var(--radius);
      padding: 14px 12px;
      text-align: center;
      background: var(--surface-2);
      cursor: pointer;
      transition: border-color .2s, background .2s;
    }
    .file-upload-area:hover {
      border-color: var(--accent-mid);
      background: var(--accent-light);
    }
    .file-upload-icon {
      font-size: 22px;
      margin-bottom: 6px;
    }
    .file-upload-hint {
      font-size: 11px;
      color: var(--text-muted);
      margin-top: 4px;
    }
    .file-input {
      width: 100%;
      font-size: 12px;
      font-family: var(--ff-body);
      color: var(--text-secondary);
    }
    .file-input::file-selector-button {
      background: var(--accent-light);
      color: var(--accent-dark);
      border: 1px solid rgba(59,114,184,.25);
      border-radius: 6px;
      padding: 5px 10px;
      font-size: 11.5px;
      font-family: var(--ff-body);
      font-weight: 500;
      cursor: pointer;
      margin-right: 8px;
      transition: background .18s;
    }
    .file-input::file-selector-button:hover {
      background: rgba(59,114,184,.15);
    }
    
    .select-input {
      width: 100%;
      padding: 9px 12px;
      background: var(--surface-2);
      border: 1px solid var(--border-2);
      border-radius: var(--radius);
      font-family: var(--ff-body);
      font-size: 13px;
      color: var(--text-primary);
      cursor: pointer;
      appearance: none;
      background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='8' viewBox='0 0 12 8'%3E%3Cpath d='M1 1l5 5 5-5' stroke='%238795a8' stroke-width='1.5' fill='none' stroke-linecap='round'/%3E%3C/svg%3E");
      background-repeat: no-repeat;
      background-position: right 12px center;
      padding-right: 32px;
      transition: border-color .18s;
    }
    .select-input:focus {
      outline: none;
      border-color: var(--accent);
      box-shadow: 0 0 0 3px rgba(59,114,184,.1);
    }
    
    .section-divider {
      height: 1px;
      background: var(--border);
      margin: 4px 0 18px;
    }
    
    .run-btn {
      display: block;
      width: 100%;
      padding: 11px;
      border-radius: var(--radius);
      font-family: var(--ff-body);
      font-size: 14px;
      font-weight: 600;
      letter-spacing: .01em;
      text-align: center;
      border: none;
      cursor: pointer;
      margin-top: 6px;
      transition: opacity .2s, transform .15s;
    }
    .run-btn:hover {
      opacity: .9;
      transform: translateY(-1px);
    }
    .run-btn:disabled {
      opacity: .6;
      cursor: not-allowed;
      transform: none;
    }
    .run-btn-tlc { background: var(--tlc); color: white; box-shadow: 0 3px 10px rgba(46,125,111,.3); }
    .run-btn-qlc { background: var(--qlc); color: white; box-shadow: 0 3px 10px rgba(123,79,166,.3); }

    /* NAND MEMORY MAP */
    .memory-map-panel { grid-column: 2; grid-row: 1; }
    .nand-grid {
      display: grid;
      gap: 3px;
      width: 100%;
    }
    .nand-grid-tlc { grid-template-columns: repeat(12, 1fr); }
    .nand-grid-qlc { grid-template-columns: repeat(16, 1fr); }
    
    .nand-block {
      aspect-ratio: 1;
      border-radius: 3px;
      border: 1px solid transparent;
      transition: background .4s, border-color .4s;
    }
    
    .b-clean-tlc  { background: #c8e6e2; border-color: rgba(46,125,111,.2); }
    .b-warn-tlc   { background: #f6d88a; border-color: rgba(184,124,42,.3); }
    .b-err-tlc    { background: #f4a383; border-color: rgba(192,57,43,.3); }
    .b-rep-tlc    { background: #a8d8a8; border-color: rgba(76,175,125,.3); }
    
    .b-clean-qlc  { background: #ddd0f0; border-color: rgba(123,79,166,.2); }
    .b-warn-qlc   { background: #f6d88a; border-color: rgba(184,124,42,.3); }
    .b-err-qlc    { background: #f4a383; border-color: rgba(192,57,43,.3); }
    .b-rep-qlc    { background: #9fcfc9; border-color: rgba(46,125,111,.3); }

    /* AI PANEL */
    .ai-panel { grid-column: 3; grid-row: 1; }
    .risk-score-block {
      background: var(--surface-2);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 14px;
      margin-bottom: 16px;
    }
    .risk-json {
      font-family: var(--ff-mono);
      font-size: 11.5px;
      background: #1e2a38;
      color: #a8c0d6;
      padding: 12px 14px;
      border-radius: 8px;
      line-height: 1.8;
      margin-bottom: 12px;
      overflow-x: auto;
      white-space: pre;
    }
    .risk-gauge-wrap {
      position: relative;
      height: 8px;
      background: var(--border);
      border-radius: 100px;
      overflow: hidden;
      margin-bottom: 6px;
    }
    .risk-gauge-fill {
      position: absolute;
      left: 0;
      top: 0;
      bottom: 0;
      border-radius: 100px;
      transition: width .6s ease, background .6s ease;
    }
    .risk-gauge-labels {
      display: flex;
      justify-content: space-between;
      font-family: var(--ff-mono);
      font-size: 10px;
      color: var(--text-muted);
    }
    .repair-method-block {
      margin-top: 16px;
    }
    .repair-row {
      display: flex;
      flex-direction: column;
      gap: 7px;
    }
    .repair-tier {
      display: flex;
      align-items: flex-start;
      gap: 10px;
      padding: 9px 11px;
      border-radius: var(--radius);
      border: 1px solid var(--border);
      background: var(--surface-2);
      transition: border-color .3s, background .3s, box-shadow .3s;
    }
    .repair-tier-indicator {
      width: 6px;
      height: 6px;
      border-radius: 50%;
      margin-top: 6px;
      flex-shrink: 0;
    }
    .repair-tier-name {
      font-size: 12.5px;
      font-weight: 600;
      color: var(--text-primary);
      transition: color .3s;
    }
    .repair-tier.active-repair {
      border-color: var(--accent);
      background: var(--accent-light);
      box-shadow: 0 0 0 2px rgba(59,114,184,.08);
    }
    .repair-tier.active-repair .repair-tier-name  { color: var(--accent-dark); }
    
    .repair-tier.active-critical {
      border-color: #c0392b !important;
      background: rgba(192,57,43,.05) !important;
      box-shadow: 0 0 0 2px rgba(192,57,43,.08) !important;
    }
    .repair-tier.active-critical .repair-tier-name  { color: #8b1a1a !important; }

    /* PIPELINE PANEL */
    .pipeline-panel { grid-column: 2 / -1; grid-row: 2; }
    .pipeline-grid {
      display: flex;
      gap: 10px;
      align-items: stretch;
      overflow-x: auto;
      padding-bottom: 6px;
    }
    .pipeline-box {
      flex: 1;
      min-width: 140px;
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 14px;
      background: var(--surface-2);
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .pipeline-arrow {
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 18px;
      color: var(--text-muted);
      flex-shrink: 0;
    }
    .pipeline-label {
      font-family: var(--ff-mono);
      font-size: 10px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: .1em;
      color: var(--text-muted);
      margin-bottom: 4px;
      border-bottom: 1px solid var(--border);
      padding-bottom: 4px;
    }
    .pipeline-data {
      font-family: var(--ff-mono);
      font-size: 10.5px;
      color: var(--text-secondary);
      line-height: 1.6;
      word-break: break-all;
      flex: 1;
      overflow-y: auto;
      max-height: 100px;
    }
    .pipeline-meta {
      font-family: var(--ff-mono);
      font-size: 9.5px;
      color: var(--accent-dark);
      background: var(--accent-light);
      padding: 3px 6px;
      border-radius: 4px;
      margin-top: 4px;
      word-break: break-all;
    }

    /* METRICS PANEL */
    .metrics-panel { grid-column: 2 / -1; grid-row: 3; }
    .diff-list {
      display: flex;
      flex-direction: column;
      gap: 14px;
      margin-top: 6px;
    }
    .diff-row {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding-bottom: 10px;
      border-bottom: 1px dashed var(--border-2);
      font-size: 14px;
      color: var(--text-secondary);
    }
    .diff-row:last-child {
      border-bottom: none;
      padding-bottom: 0;
    }
    .diff-label {
      font-weight: 400;
      color: #556070;
    }
    .diff-value {
      font-weight: 700;
      color: var(--text-primary);
      font-family: var(--ff-body);
    }
    .diff-value.damage { color: #c0392b; }
    .diff-value.integrity { color: #2e7d6f; }

    /* TEXT PREVIEW PANEL */
    .text-panel { grid-column: 2 / -1; grid-row: 4; }

    /* HEX PREVIEW PANEL */
    .hex-panel { grid-column: 2 / -1; grid-row: 5; }
    
    .hex-tabs {
      display: flex;
      gap: 4px;
      margin-bottom: 12px;
    }
    .hex-tab {
      font-family: var(--ff-mono);
      font-size: 11px;
      font-weight: 500;
      text-transform: uppercase;
      letter-spacing: .09em;
      padding: 5px 14px;
      border-radius: 100px;
      border: 1px solid var(--border);
      background: var(--surface-2);
      color: var(--text-muted);
      cursor: pointer;
      transition: background .18s, color .18s, border-color .18s;
    }
    .hex-tab.active {
      background: var(--accent-light);
      color: var(--accent-dark);
      border-color: rgba(59,114,184,.35);
    }
    .hex-content { display: none; }
    .hex-content.active { display: block; }
    
    .hex-block {
      font-family: var(--ff-mono);
      font-size: 11.5px;
      background: #1e2a38;
      color: #a8c0d6;
      padding: 14px 16px;
      border-radius: 8px;
      line-height: 1.9;
      word-break: break-all;
      white-space: pre-wrap;
      max-height: 150px;
      overflow-y: auto;
    }

    /* CELL TABLE PANEL */
    .cell-panel { grid-column: 2 / -1; grid-row: 6; }
    
    .cell-tabs {
      display: flex;
      gap: 4px;
      margin-bottom: 12px;
    }
    .cell-tab {
      font-family: var(--ff-mono);
      font-size: 11px;
      font-weight: 500;
      text-transform: uppercase;
      letter-spacing: .09em;
      padding: 5px 14px;
      border-radius: 100px;
      border: 1px solid var(--border);
      background: var(--surface-2);
      color: var(--text-muted);
      cursor: pointer;
      transition: background .18s, color .18s, border-color .18s;
    }
    .cell-tab.active {
      background: var(--tlc-light);
      color: var(--tlc);
      border-color: rgba(46,125,111,.3);
    }
    .cell-content { display: none; }
    .cell-content.active { display: block; }
    
    .cell-table-wrap {
      overflow-x: auto;
      max-height: 240px;
      overflow-y: auto;
      border: 1px solid var(--border);
      border-radius: var(--radius);
    }
    .cell-table {
      width: 100%;
      border-collapse: collapse;
      font-family: var(--ff-mono);
      font-size: 11.5px;
    }
    .cell-table thead {
      position: sticky;
      top: 0;
      background: var(--surface-2);
      z-index: 1;
    }
    .cell-table th {
      padding: 8px 12px;
      text-align: left;
      font-size: 10.5px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: .08em;
      color: var(--text-muted);
      border-bottom: 1px solid var(--border);
    }
    .cell-table td {
      padding: 6px 12px;
      border-bottom: 1px solid var(--border);
      color: var(--text-secondary);
    }
    .cell-table tbody tr:last-child td { border-bottom: none; }
    .cell-table tbody tr:hover td { background: var(--surface-2); }
    
    .level-badge {
      display: inline-block;
      min-width: 26px;
      text-align: center;
      padding: 2px 7px;
      border-radius: 100px;
      font-size: 10.5px;
      font-weight: 600;
    }

    /* MISC */
    .spin {
      display: inline-block;
      animation: spin .7s linear infinite;
    }
    @keyframes spin { 100% { transform: rotate(360deg); } }
    
    #sim-toast {
      position: fixed;
      bottom: 24px;
      left: 50%;
      transform: translateX(-50%);
      background: #c0392b;
      color: white;
      padding: 10px 20px;
      border-radius: 8px;
      font-family: var(--ff-mono);
      font-size: 12px;
      box-shadow: var(--shadow-md);
      opacity: 0;
      pointer-events: none;
      transition: opacity .3s;
      z-index: 9999;
    }
    #sim-toast.show { opacity: 1; }
    
    ::-webkit-scrollbar { width: 5px; height: 5px; }
    ::-webkit-scrollbar-track { background: transparent; }
    ::-webkit-scrollbar-thumb { background: var(--border-2); border-radius: 100px; }
    ::-webkit-scrollbar-thumb:hover { background: var(--text-muted); }
  </style>
</head>
<body>

<div id="sim-toast"></div>

<section id="landing" class="section">
  <div class="landing-header">
    <div class="project-eyebrow">Simulation Interface v3.0</div>
    <h1 class="project-title">AI-Driven <em>Adaptive</em> Error Correcting Storage &mdash; DNA Repair System</h1>
    <p class="landing-subtitle">Pick a storage architecture to begin &mdash; full pipeline with TLC/QLC cell visualizations</p>
  </div>
  <div class="landing-body">
    <div class="context-box">
      <div class="context-icon">&#x1F9EC;</div>
      <div>
        <h2 class="context-headline">Why simulate TLC vs QLC?</h2>
        <p class="context-body">
          This system models NAND flash storage architectures through the lens of biological DNA repair.
          <strong>TLC (Triple-Level Cell)</strong> stores 3 bits per cell, offering lower error rates and
          greater thermal stability.
          <strong>QLC (Quad-Level Cell)</strong> packs 4 bits per cell, which dramatically increases storage
          density but makes it far more vulnerable to errors.
        </p>
      </div>
    </div>
    <a href="#tlc" class="arch-card arch-card-tlc">
      <span class="arch-badge arch-badge-tlc">&#x2B21; TLC Architecture</span>
      <h2 class="arch-card-title">Triple-Level Cell<br/>NAND Flash</h2>
      <p class="arch-card-desc">Simulates stable, production-grade storage with moderate bit-error rates.</p>
      <div class="arch-cta"><span class="arch-cta-text">Simulate in TLC</span><span class="arch-cta-arrow">&rarr;</span></div>
    </a>
    <a href="#qlc" class="arch-card arch-card-qlc">
      <span class="arch-badge arch-badge-qlc">&#x2B21; QLC Architecture</span>
      <h2 class="arch-card-title">Quad-Level Cell<br/>NAND Flash</h2>
      <p class="arch-card-desc">Stress-tests the AI model against high-density, error-prone flash.</p>
      <div class="arch-cta"><span class="arch-cta-text">Simulate in QLC</span><span class="arch-cta-arrow">&rarr;</span></div>
    </a>
  </div>
</section>

<section id="tlc" class="section">
  <div class="dash-shell">
    <header class="dash-topbar">
      <a href="#landing" class="back-link">&larr; Back</a>
      <div class="topbar-divider"></div>
      <span class="topbar-title">TLC NAND Flash &mdash; Simulation Dashboard</span>
      <span class="topbar-badge topbar-badge-tlc">TLC &middot; 3-bit/cell</span>
      <div class="topbar-status"><span class="status-dot"></span><span id="tlc-status-text">Ready</span></div>
    </header>
    <div class="dash-grid">

      <div class="panel controls-panel">
        <div class="panel-header">
          <div class="panel-icon" style="background:#e6f4f2;">&#x2699;&#xFE0F;</div>
          <span class="panel-title">Simulation Controls</span>
        </div>
        <div class="panel-body">
          <div class="form-group">
            <label class="form-label">&#x1F4C4; Original File</label>
            <div class="file-upload-area">
              <input type="file" id="tlc-file-input" class="file-input" />
            </div>
          </div>
          <div class="form-group">
            <label class="form-label">&#x1F4CA; Health Metrics (CSV)</label>
            <div class="file-upload-area">
              <input type="file" id="tlc-health-input" class="file-input" accept=".csv" />
            </div>
          </div>
          <div class="form-group">
            <label class="form-label">&#x1F4BE; Backup File</label>
            <div class="file-upload-area">
              <input type="file" id="tlc-backup-input" class="file-input" />
            </div>
          </div>
          <div class="form-group">
            <label class="form-label">&#x1F5C3; Replica Files</label>
            <div class="file-upload-area">
              <input type="file" id="tlc-replicas-input" class="file-input" multiple />
            </div>
          </div>
          <div class="section-divider"></div>
          <div class="form-group">
            <label class="form-label">Corruption Type</label>
            <select id="tlc-corruption" class="select-input">
              <option value="random_bit_flip">Random Bit Flips</option>
              <option value="burst_errors">Burst Errors</option>
              <option value="retention_corruption">Retention Corruption</option>
              <option value="neighbor_interference">Neighbor Interference</option>
            </select>
          </div>
          <button id="tlc-run-btn" class="run-btn run-btn-tlc">&#x25B6; Run Pipeline</button>
        </div>
      </div>

      <div class="panel memory-map-panel">
        <div class="panel-header">
          <div class="panel-icon" style="background:#e6f4f2;">&#x1F5FA;&#xFE0F;</div>
          <span class="panel-title">TLC NAND Array &mdash; Memory Map</span>
        </div>
        <div class="panel-body" style="padding:14px;">
          <div class="nand-grid nand-grid-tlc" id="tlc-nand-grid"></div>
        </div>
      </div>

      <div class="panel ai-panel">
        <div class="panel-header">
          <div class="panel-icon" style="background:#eaf1fb;">&#x1F916;</div>
          <span class="panel-title">AI Risk Predictor</span>
        </div>
        <div class="panel-body">
          <div class="risk-score-block">
            <pre class="risk-json" id="tlc-json-display">Waiting for data...</pre>
            <div class="risk-gauge-wrap"><div class="risk-gauge-fill" id="tlc-gauge-fill" style="width:0%;"></div></div>
            <div class="risk-gauge-labels"><span>Low (0.0)</span><span id="tlc-gauge-label">Run simulation</span><span>Fatal (1.0)</span></div>
          </div>
          <div class="repair-method-block">
            <div class="repair-row">
              <div class="repair-tier" id="tlc-tier-0"><div class="repair-tier-indicator"></div><div><div class="repair-tier-name">Proofreading</div></div></div>
              <div class="repair-tier" id="tlc-tier-1"><div class="repair-tier-indicator"></div><div><div class="repair-tier-name">Hamming Code Correction</div></div></div>
              <div class="repair-tier" id="tlc-tier-2"><div class="repair-tier-indicator"></div><div><div class="repair-tier-name">Excision Repair</div></div></div>
              <div class="repair-tier" id="tlc-tier-3"><div class="repair-tier-indicator"></div><div><div class="repair-tier-name">LDPC / Reed-Solomon ECC</div></div></div>
              <div class="repair-tier" id="tlc-tier-4"><div class="repair-tier-indicator"></div><div><div class="repair-tier-name">Homologous Recombination</div></div></div>
              <div class="repair-tier" id="tlc-tier-5"><div class="repair-tier-indicator"></div><div><div class="repair-tier-name">Apoptosis &mdash; Migrate Block</div></div></div>
            </div>
          </div>
        </div>
      </div>

      <div class="panel pipeline-panel">
        <div class="panel-header">
          <div class="panel-icon" style="background:#e6f4f2;">&#x2705;</div>
          <span class="panel-title">End-to-End Execution Pipeline</span>
        </div>
        <div class="panel-body">
          <div class="pipeline-grid">
            <div class="pipeline-box">
              <div class="pipeline-label">1. Raw Input</div>
              <div class="pipeline-data" id="tlc-raw-data">...</div>
            </div>
            <div class="pipeline-arrow">&rarr;</div>
            <div class="pipeline-box">
              <div class="pipeline-label">2. Encoded + ECC</div>
              <div class="pipeline-data" id="tlc-enc-data">...</div>
              <div class="pipeline-meta" id="tlc-cell-states">Voltage Lvl: ...</div>
            </div>
            <div class="pipeline-arrow">&rarr;</div>
            <div class="pipeline-box">
              <div class="pipeline-label">3. Hardware Noise</div>
              <div class="pipeline-data" id="tlc-cor-data" style="color:#c0392b;">...</div>
            </div>
            <div class="pipeline-arrow">&rarr;</div>
            <div class="pipeline-box">
              <div class="pipeline-label">4. DNA Repaired</div>
              <div class="pipeline-data" id="tlc-rep-data" style="color:#2e7d6f;">...</div>
            </div>
          </div>
        </div>
      </div>

      <div class="panel metrics-panel">
        <div class="panel-header">
          <div class="panel-icon" style="background:#eaf1fb;">📊</div>
          <span class="panel-title">MATHEMATICAL DIFFS</span>
        </div>
        <div class="panel-body">
          <div class="diff-list">
            <div class="diff-row">
              <span class="diff-label">Logical Data Size</span>
              <span class="diff-value" id="tlc-diff-logical">0 Bytes</span>
            </div>
            <div class="diff-row">
              <span class="diff-label">Physical Cells Used</span>
              <span class="diff-value" id="tlc-diff-cells">0 Cells</span>
            </div>
            <div class="diff-row">
              <span class="diff-label">Physical Damage</span>
              <span class="diff-value damage" id="tlc-diff-damage">0 Byte Diffs</span>
            </div>
            <div class="diff-row">
              <span class="diff-label">Post-Repair Integrity</span>
              <span class="diff-value integrity" id="tlc-diff-unrecovered">0 Unrecovered Bytes</span>
            </div>
            <div class="diff-row">
              <span class="diff-label">ECC Recovery Rate</span>
              <span class="diff-value" id="tlc-diff-recovery" style="color: var(--accent);">0% Fixed</span>
            </div>
            <div class="diff-row">
              <span class="diff-label">Overall Data Accuracy</span>
              <span class="diff-value" id="tlc-diff-accuracy" style="color: var(--tlc);">100% Intact</span>
            </div>
          </div>
        </div>
      </div>

      <div class="panel text-panel">
        <div class="panel-header">
          <div class="panel-icon" style="background:#e6f4f2;">📝</div>
          <span class="panel-title">Text Previews (Human Readable)</span>
        </div>
        <div class="panel-body">
          <div class="hex-tabs">
            <button class="hex-tab active" onclick="switchTab(this,'tlc-text','tlc-text-orig')">Original</button>
            <button class="hex-tab" onclick="switchTab(this,'tlc-text','tlc-text-corr')">Corrupted</button>
            <button class="hex-tab" onclick="switchTab(this,'tlc-text','tlc-text-rep')">Repaired</button>
          </div>
          <div id="tlc-text-orig" class="hex-content active"><div class="hex-block" id="tlc-textblock-orig">Run pipeline to see text data.</div></div>
          <div id="tlc-text-corr" class="hex-content"><div class="hex-block" id="tlc-textblock-corr">Run pipeline to see text data.</div></div>
          <div id="tlc-text-rep"  class="hex-content"><div class="hex-block" id="tlc-textblock-rep">Run pipeline to see text data.</div></div>
        </div>
      </div>

      <div class="panel hex-panel">
        <div class="panel-header">
          <div class="panel-icon" style="background:#e6f4f2;">&#x1F50D;</div>
          <span class="panel-title">Hex Previews</span>
        </div>
        <div class="panel-body">
          <div class="hex-tabs">
            <button class="hex-tab active" onclick="switchTab(this,'tlc-hex','tlc-hex-orig')">Original</button>
            <button class="hex-tab" onclick="switchTab(this,'tlc-hex','tlc-hex-corr')">Corrupted</button>
            <button class="hex-tab" onclick="switchTab(this,'tlc-hex','tlc-hex-rep')">Repaired</button>
          </div>
          <div id="tlc-hex-orig" class="hex-content active"><div class="hex-block" id="tlc-hexblock-orig">Run pipeline to see hex data.</div></div>
          <div id="tlc-hex-corr" class="hex-content"><div class="hex-block" id="tlc-hexblock-corr">Run pipeline to see hex data.</div></div>
          <div id="tlc-hex-rep"  class="hex-content"><div class="hex-block" id="tlc-hexblock-rep">Run pipeline to see hex data.</div></div>
        </div>
      </div>

      <div class="panel cell-panel">
        <div class="panel-header">
          <div class="panel-icon" style="background:#e6f4f2;">&#x26A1;</div>
          <span class="panel-title">TLC Cell Voltage Levels (3-bit groups)</span>
          <span class="panel-tag">L0 – L7</span>
        </div>
        <div class="panel-body">
          <div class="cell-tabs">
            <button class="cell-tab active" onclick="switchTab(this,'tlc-cell','tlc-cell-orig')">Original</button>
            <button class="cell-tab" onclick="switchTab(this,'tlc-cell','tlc-cell-rep')">Repaired</button>
          </div>
          <div id="tlc-cell-orig" class="cell-content active">
            <div class="cell-table-wrap">
              <table class="cell-table" id="tlc-tbl-orig">
                <thead><tr><th>#</th><th>3-bit group</th><th>TLC Level</th><th>State</th></tr></thead>
                <tbody><tr><td colspan="4" style="text-align:center;color:var(--text-muted);padding:20px;">Run pipeline to populate.</td></tr></tbody>
              </table>
            </div>
          </div>
          <div id="tlc-cell-rep" class="cell-content">
            <div class="cell-table-wrap">
              <table class="cell-table" id="tlc-tbl-rep">
                <thead><tr><th>#</th><th>3-bit group</th><th>TLC Level</th><th>State</th></tr></thead>
                <tbody><tr><td colspan="4" style="text-align:center;color:var(--text-muted);padding:20px;">Run pipeline to populate.</td></tr></tbody>
              </table>
            </div>
          </div>
        </div>
      </div>

    </div>
  </div>
</section>

<section id="qlc" class="section">
  <div class="dash-shell">
    <header class="dash-topbar">
      <a href="#landing" class="back-link">&larr; Back</a>
      <div class="topbar-divider"></div>
      <span class="topbar-title">QLC NAND Flash &mdash; Simulation Dashboard</span>
      <span class="topbar-badge topbar-badge-qlc">QLC &middot; 4-bit/cell</span>
      <div class="topbar-status"><span class="status-dot"></span><span id="qlc-status-text">Ready</span></div>
    </header>
    <div class="dash-grid">

      <div class="panel controls-panel">
        <div class="panel-header">
          <div class="panel-icon" style="background:#f2ecfa;">&#x2699;&#xFE0F;</div>
          <span class="panel-title">Simulation Controls</span>
        </div>
        <div class="panel-body">
          <div class="form-group">
            <label class="form-label">&#x1F4C4; Original File</label>
            <div class="file-upload-area">
              <input type="file" id="qlc-file-input" class="file-input" />
            </div>
          </div>
          <div class="form-group">
            <label class="form-label">&#x1F4CA; Health Metrics (CSV)</label>
            <div class="file-upload-area">
              <input type="file" id="qlc-health-input" class="file-input" accept=".csv" />
            </div>
          </div>
          <div class="form-group">
            <label class="form-label">&#x1F4BE; Backup File</label>
            <div class="file-upload-area">
              <input type="file" id="qlc-backup-input" class="file-input" />
            </div>
          </div>
          <div class="form-group">
            <label class="form-label">&#x1F5C3; Replica Files</label>
            <div class="file-upload-area">
              <input type="file" id="qlc-replicas-input" class="file-input" multiple />
            </div>
          </div>
          <div class="section-divider"></div>
          <div class="form-group">
            <label class="form-label">Corruption Type</label>
            <select id="qlc-corruption" class="select-input">
              <option value="random_bit_flip">Random Bit Flips</option>
              <option value="burst_errors">Burst Errors</option>
              <option value="retention_corruption">Retention Corruption</option>
              <option value="neighbor_interference">Neighbor Interference</option>
            </select>
          </div>
          <button id="qlc-run-btn" class="run-btn run-btn-qlc">&#x25B6; Run Pipeline</button>
        </div>
      </div>

      <div class="panel memory-map-panel">
        <div class="panel-header">
          <div class="panel-icon" style="background:#f2ecfa;">&#x1F5FA;&#xFE0F;</div>
          <span class="panel-title">QLC NAND Array &mdash; Memory Map</span>
        </div>
        <div class="panel-body" style="padding:14px;">
          <div class="nand-grid nand-grid-qlc" id="qlc-nand-grid"></div>
        </div>
      </div>

      <div class="panel ai-panel">
        <div class="panel-header">
          <div class="panel-icon" style="background:#f2ecfa;">&#x1F916;</div>
          <span class="panel-title">AI Risk Predictor</span>
        </div>
        <div class="panel-body">
          <div class="risk-score-block">
            <pre class="risk-json" id="qlc-json-display">Waiting for data...</pre>
            <div class="risk-gauge-wrap"><div class="risk-gauge-fill" id="qlc-gauge-fill" style="width:0%;"></div></div>
            <div class="risk-gauge-labels"><span>Low (0.0)</span><span id="qlc-gauge-label">Run simulation</span><span>Fatal (1.0)</span></div>
          </div>
          <div class="repair-method-block">
            <div class="repair-row">
              <div class="repair-tier" id="qlc-tier-0"><div class="repair-tier-indicator"></div><div><div class="repair-tier-name">Proofreading</div></div></div>
              <div class="repair-tier" id="qlc-tier-1"><div class="repair-tier-indicator"></div><div><div class="repair-tier-name">Hamming Code Correction</div></div></div>
              <div class="repair-tier" id="qlc-tier-2"><div class="repair-tier-indicator"></div><div><div class="repair-tier-name">Excision Repair</div></div></div>
              <div class="repair-tier" id="qlc-tier-3"><div class="repair-tier-indicator"></div><div><div class="repair-tier-name">LDPC / Reed-Solomon ECC</div></div></div>
              <div class="repair-tier" id="qlc-tier-4"><div class="repair-tier-indicator"></div><div><div class="repair-tier-name">Homologous Recombination</div></div></div>
              <div class="repair-tier" id="qlc-tier-5"><div class="repair-tier-indicator"></div><div><div class="repair-tier-name">Apoptosis &mdash; Migrate Block</div></div></div>
            </div>
          </div>
        </div>
      </div>

      <div class="panel pipeline-panel">
        <div class="panel-header">
          <div class="panel-icon" style="background:#f2ecfa;">&#x2705;</div>
          <span class="panel-title">End-to-End Execution Pipeline</span>
        </div>
        <div class="panel-body">
          <div class="pipeline-grid">
            <div class="pipeline-box">
              <div class="pipeline-label">1. Raw Input</div>
              <div class="pipeline-data" id="qlc-raw-data">...</div>
            </div>
            <div class="pipeline-arrow">&rarr;</div>
            <div class="pipeline-box">
              <div class="pipeline-label">2. Encoded + ECC</div>
              <div class="pipeline-data" id="qlc-enc-data">...</div>
              <div class="pipeline-meta" id="qlc-cell-states">Voltage Lvl: ...</div>
            </div>
            <div class="pipeline-arrow">&rarr;</div>
            <div class="pipeline-box">
              <div class="pipeline-label">3. Hardware Noise</div>
              <div class="pipeline-data" id="qlc-cor-data" style="color:#c0392b;">...</div>
            </div>
            <div class="pipeline-arrow">&rarr;</div>
            <div class="pipeline-box">
              <div class="pipeline-label">4. DNA Repaired</div>
              <div class="pipeline-data" id="qlc-rep-data" style="color:#2e7d6f;">...</div>
            </div>
          </div>
        </div>
      </div>

      <div class="panel metrics-panel">
        <div class="panel-header">
          <div class="panel-icon" style="background:#f2ecfa;">📊</div>
          <span class="panel-title">MATHEMATICAL DIFFS</span>
        </div>
        <div class="panel-body">
          <div class="diff-list">
            <div class="diff-row">
              <span class="diff-label">Logical Data Size</span>
              <span class="diff-value" id="qlc-diff-logical">0 Bytes</span>
            </div>
            <div class="diff-row">
              <span class="diff-label">Physical Cells Used</span>
              <span class="diff-value" id="qlc-diff-cells">0 Cells</span>
            </div>
            <div class="diff-row">
              <span class="diff-label">Physical Damage</span>
              <span class="diff-value damage" id="qlc-diff-damage">0 Byte Diffs</span>
            </div>
            <div class="diff-row">
              <span class="diff-label">Post-Repair Integrity</span>
              <span class="diff-value integrity" id="qlc-diff-unrecovered">0 Unrecovered Bytes</span>
            </div>
            <div class="diff-row">
              <span class="diff-label">ECC Recovery Rate</span>
              <span class="diff-value" id="qlc-diff-recovery" style="color: var(--accent);">0% Fixed</span>
            </div>
            <div class="diff-row">
              <span class="diff-label">Overall Data Accuracy</span>
              <span class="diff-value" id="qlc-diff-accuracy" style="color: var(--tlc);">100% Intact</span>
            </div>
          </div>
        </div>
      </div>

      <div class="panel text-panel">
        <div class="panel-header">
          <div class="panel-icon" style="background:#f2ecfa;">📝</div>
          <span class="panel-title">Text Previews (Human Readable)</span>
        </div>
        <div class="panel-body">
          <div class="hex-tabs">
            <button class="hex-tab active" onclick="switchTab(this,'qlc-text','qlc-text-orig')">Original</button>
            <button class="hex-tab" onclick="switchTab(this,'qlc-text','qlc-text-corr')">Corrupted</button>
            <button class="hex-tab" onclick="switchTab(this,'qlc-text','qlc-text-rep')">Repaired</button>
          </div>
          <div id="qlc-text-orig" class="hex-content active"><div class="hex-block" id="qlc-textblock-orig">Run pipeline to see text data.</div></div>
          <div id="qlc-text-corr" class="hex-content"><div class="hex-block" id="qlc-textblock-corr">Run pipeline to see text data.</div></div>
          <div id="qlc-text-rep"  class="hex-content"><div class="hex-block" id="qlc-textblock-rep">Run pipeline to see text data.</div></div>
        </div>
      </div>

      <div class="panel hex-panel">
        <div class="panel-header">
          <div class="panel-icon" style="background:#f2ecfa;">&#x1F50D;</div>
          <span class="panel-title">Hex Previews</span>
        </div>
        <div class="panel-body">
          <div class="hex-tabs">
            <button class="hex-tab active" onclick="switchTab(this,'qlc-hex','qlc-hex-orig')">Original</button>
            <button class="hex-tab" onclick="switchTab(this,'qlc-hex','qlc-hex-corr')">Corrupted</button>
            <button class="hex-tab" onclick="switchTab(this,'qlc-hex','qlc-hex-rep')">Repaired</button>
          </div>
          <div id="qlc-hex-orig" class="hex-content active"><div class="hex-block" id="qlc-hexblock-orig">Run pipeline to see hex data.</div></div>
          <div id="qlc-hex-corr" class="hex-content"><div class="hex-block" id="qlc-hexblock-corr">Run pipeline to see hex data.</div></div>
          <div id="qlc-hex-rep"  class="hex-content"><div class="hex-block" id="qlc-hexblock-rep">Run pipeline to see hex data.</div></div>
        </div>
      </div>

      <div class="panel cell-panel">
        <div class="panel-header">
          <div class="panel-icon" style="background:#f2ecfa;">&#x26A1;</div>
          <span class="panel-title">QLC Cell Voltage Levels (4-bit groups)</span>
          <span class="panel-tag">L0 – L15</span>
        </div>
        <div class="panel-body">
          <div class="cell-tabs">
            <button class="cell-tab active" onclick="switchTab(this,'qlc-cell','qlc-cell-orig')">Original</button>
            <button class="cell-tab" onclick="switchTab(this,'qlc-cell','qlc-cell-rep')">Repaired</button>
          </div>
          <div id="qlc-cell-orig" class="cell-content active">
            <div class="cell-table-wrap">
              <table class="cell-table" id="qlc-tbl-orig">
                <thead><tr><th>#</th><th>4-bit group</th><th>QLC Level</th></tr></thead>
                <tbody><tr><td colspan="3" style="text-align:center;color:var(--text-muted);padding:20px;">Run pipeline to populate.</td></tr></tbody>
              </table>
            </div>
          </div>
          <div id="qlc-cell-rep" class="cell-content">
            <div class="cell-table-wrap">
              <table class="cell-table" id="qlc-tbl-rep">
                <thead><tr><th>#</th><th>4-bit group</th><th>QLC Level</th></tr></thead>
                <tbody><tr><td colspan="3" style="text-align:center;color:var(--text-muted);padding:20px;">Run pipeline to populate.</td></tr></tbody>
              </table>
            </div>
          </div>
        </div>
      </div>

    </div>
  </div>
</section>

<script>
(function () {
  'use strict';

  // ---- TOAST ----
  function showToast(msg, ms) {
    ms = ms || 4000;
    var t = document.getElementById('sim-toast');
    t.textContent = msg;
    t.classList.add('show');
    setTimeout(function () { t.classList.remove('show'); }, ms);
  }

  // ---- TAB SWITCHER ----
  window.switchTab = function (btn, groupPrefix, targetId) {
    var parent = btn.closest('.panel-body');
    parent.querySelectorAll('.hex-tab, .cell-tab').forEach(function (b) { b.classList.remove('active'); });
    parent.querySelectorAll('.hex-content, .cell-content').forEach(function (c) { c.classList.remove('active'); });
    btn.classList.add('active');
    document.getElementById(targetId).classList.add('active');
  };

  // ---- NAND GRID INIT ----
  function initGrid(arch) {
    var grid = document.getElementById(arch + '-nand-grid');
    if (!grid) return;
    grid.innerHTML = '';
    var count = (arch === 'tlc') ? 96 : 128;
    for (var i = 0; i < count; i++) {
      var d = document.createElement('div');
      d.className = 'nand-block b-clean-' + arch;
      grid.appendChild(d);
    }
  }

  document.addEventListener('DOMContentLoaded', function () {
    initGrid('tlc');
    initGrid('qlc');
  });

  // ---- REPAIR TIER MAPPING ----
  function actionToTierIndex(action) {
    if (!action) return -1;
    var a = action.toLowerCase();
    if (a.indexOf('proofreading') !== -1) return 0;
    if (a.indexOf('hamming') !== -1) return 1;
    if (a.indexOf('excision') !== -1) return 2;
    if (a.indexOf('ldpc') !== -1 || a.indexOf('reed') !== -1) return 3;
    if (a.indexOf('homologous') !== -1 || a.indexOf('recombination') !== -1) return 4;
    return 5;
  }

  // ---- NAND GRID ANIMATION ----
  function animateGrid(arch, affectedCount, score) {
    var grid = document.getElementById(arch + '-nand-grid');
    var blocks = Array.prototype.slice.call(grid.querySelectorAll('.nand-block'));
    blocks.forEach(function (b) { b.className = 'nand-block b-clean-' + arch; });
    var errCount  = Math.min(affectedCount, blocks.length);
    var repCount  = Math.max(1, Math.floor(errCount * 0.7));
    var critCount = score > 0.7 ? Math.floor(errCount * 0.3) : 0;
    var indices   = blocks.map(function (_, i) { return i; }).sort(function () { return Math.random() - 0.5; });
    var ptr = 0;
    for (var i = 0; i < critCount && ptr < indices.length; i++, ptr++) {
      blocks[indices[ptr]].className = 'nand-block b-err-' + arch;
    }
    for (var j = 0; j < (errCount - critCount) && ptr < indices.length; j++, ptr++) {
      blocks[indices[ptr]].className = 'nand-block b-warn-' + arch;
    }
    setTimeout(function () {
      indices.slice(0, repCount).forEach(function (idx) {
        blocks[idx].className = 'nand-block b-rep-' + arch;
      });
    }, 800);
  }

  // ---- LEVEL COLOR ----
  function levelColor(level, maxLevel) {
    var pct = level / maxLevel;
    if (pct < 0.33) return '#2e7d6f';
    if (pct < 0.66) return '#b87c2a';
    return '#c0392b';
  }

  // ---- BUILD TLC TABLE ----
  function buildTlcTable(tableId, rows) {
    var tbl = document.getElementById(tableId);
    if (!tbl) return;
    var tbody = tbl.querySelector('tbody');
    tbody.innerHTML = '';
    if (!rows || rows.length === 0) {
      tbody.innerHTML = '<tr><td colspan="4" style="text-align:center;color:var(--text-muted);padding:16px;">No data.</td></tr>';
      return;
    }
    rows.forEach(function (r) {
      var tr = document.createElement('tr');
      var color = levelColor(r.level, 7);
      tr.innerHTML =
        '<td>' + r.symbol + '</td>' +
        '<td><span style="font-family:var(--ff-mono);letter-spacing:.12em;">' + r.bits + '</span></td>' +
        '<td><span class="level-badge" style="background:' + color + '22;color:' + color + ';border:1px solid ' + color + '44;">L' + r.level + '</span></td>' +
        '<td style="color:' + color + ';font-weight:600;">' + r.state + '</td>';
      tbody.appendChild(tr);
    });
  }

  // ---- BUILD QLC TABLE ----
  function buildQlcTable(tableId, rows) {
    var tbl = document.getElementById(tableId);
    if (!tbl) return;
    var tbody = tbl.querySelector('tbody');
    tbody.innerHTML = '';
    if (!rows || rows.length === 0) {
      tbody.innerHTML = '<tr><td colspan="3" style="text-align:center;color:var(--text-muted);padding:16px;">No data.</td></tr>';
      return;
    }
    rows.forEach(function (r) {
      var tr = document.createElement('tr');
      var color = levelColor(r.level, 15);
      tr.innerHTML =
        '<td>' + r.cell + '</td>' +
        '<td><span style="font-family:var(--ff-mono);letter-spacing:.12em;">' + r.bits + '</span></td>' +
        '<td><span class="level-badge" style="background:' + color + '22;color:' + color + ';border:1px solid ' + color + '44;">L' + r.level + '</span></td>';
      tbody.appendChild(tr);
    });
  }

  // ---- MAIN UI UPDATE ----
  function updatePredictor(arch, data) {
    var score  = data.risk_score;
    var isCrit = data.critical;

    // AI JSON display
    var jsonStr = JSON.stringify({
      "risk_score": Number(score.toFixed(3)),
      "action": data.repair_action,
      "confidence": Number((data.confidence || 0.94).toFixed(2)),
      "error_type": data.error_type
    }, null, 2);
    document.getElementById(arch + '-json-display').textContent = jsonStr;

    // Gauge
    var fill = document.getElementById(arch + '-gauge-fill');
    fill.style.width = Math.round(score * 100) + '%';
    fill.style.background = score < 0.4 ? '#2e7d6f' : score < 0.75 ? '#b87c2a' : '#c0392b';
    var lbl = document.getElementById(arch + '-gauge-label');
    lbl.textContent = 'Score: ' + score.toFixed(2);
    lbl.style.color = fill.style.background;

    // Repair tiers
    for (var t = 0; t <= 5; t++) {
      document.getElementById(arch + '-tier-' + t).className = 'repair-tier';
    }
    var tIdx = actionToTierIndex(data.repair_action);
    if (tIdx >= 0) {
      document.getElementById(arch + '-tier-' + tIdx).classList.add(isCrit ? 'active-critical' : 'active-repair');
    }

    // 4-stage pipeline
    document.getElementById(arch + '-raw-data').textContent  = data.hex_raw;
    document.getElementById(arch + '-enc-data').textContent  = data.hex_encoded;
    document.getElementById(arch + '-cell-states').textContent = 'Voltage Lvl: ' + data.cell_states;
    document.getElementById(arch + '-cor-data').textContent  = data.hex_corrupted;
    var repEl = document.getElementById(arch + '-rep-data');
    repEl.textContent  = data.hex_repaired;
    repEl.style.color  = (data.recovery_success >= 1.0) ? 'var(--tlc)' : 'var(--risk-high)';

    // Mathematical Diffs Render 
    if (data.metrics) {
      document.getElementById(arch + '-diff-logical').textContent = data.metrics.original_bytes.toLocaleString() + ' Bytes';
      document.getElementById(arch + '-diff-cells').textContent = data.metrics.cells_used.toLocaleString() + ' Cells';
      document.getElementById(arch + '-diff-damage').textContent = data.metrics.byte_diffs.toLocaleString() + ' Byte Diffs';
      document.getElementById(arch + '-diff-unrecovered').textContent = data.metrics.unrecovered_bytes.toLocaleString() + ' Unrecovered Bytes';
      
      // NEW METRICS RENDER
      var recRate = data.metrics.recovery_rate.toFixed(1);
      document.getElementById(arch + '-diff-recovery').textContent = recRate + '% Fixed';
      
      var acc = data.metrics.overall_accuracy.toFixed(2);
      document.getElementById(arch + '-diff-accuracy').textContent = acc + '% Intact';
      
      // Color-code the accuracy
      var accEl = document.getElementById(arch + '-diff-accuracy');
      if (data.metrics.overall_accuracy < 90) {
          accEl.style.color = 'var(--risk-high)';
      } else if (data.metrics.overall_accuracy < 100) {
          accEl.style.color = 'var(--risk-mid)';
      } else {
          accEl.style.color = 'var(--tlc)';
      }
    }

    // Hex previews
    if (data.hex_previews) {
      document.getElementById(arch + '-hexblock-orig').textContent = data.hex_previews.original  || '—';
      document.getElementById(arch + '-hexblock-corr').textContent = data.hex_previews.corrupted || '—';
      document.getElementById(arch + '-hexblock-rep').textContent  = data.hex_previews.repaired  || '—';
    }

    // Text Previews
    if (data.text_previews) {
      document.getElementById(arch + '-textblock-orig').textContent = data.text_previews.original  || '—';
      document.getElementById(arch + '-textblock-corr').textContent = data.text_previews.corrupted || '—';
      document.getElementById(arch + '-textblock-rep').textContent  = data.text_previews.repaired  || '—';
    }

    // Cell voltage tables
    if (arch === 'tlc' && data.tlc_tables) {
      buildTlcTable('tlc-tbl-orig', data.tlc_tables.original);
      buildTlcTable('tlc-tbl-rep',  data.tlc_tables.repaired);
    }
    if (arch === 'qlc' && data.qlc_tables) {
      buildQlcTable('qlc-tbl-orig', data.qlc_tables.original);
      buildQlcTable('qlc-tbl-rep',  data.qlc_tables.repaired);
    }

    animateGrid(arch, data.affected_blocks, score);
  }

  // ---- RUN SIMULATION ----
  function runSimulation(arch) {
    var fileInput     = document.getElementById(arch + '-file-input');
    var healthInput   = document.getElementById(arch + '-health-input');
    var backupInput   = document.getElementById(arch + '-backup-input');
    var replicasInput = document.getElementById(arch + '-replicas-input');
    var corruptionEl  = document.getElementById(arch + '-corruption');
    var runBtn        = document.getElementById(arch + '-run-btn');

    var file       = (fileInput     && fileInput.files.length > 0)     ? fileInput.files[0]     : null;
    var healthFile = (healthInput   && healthInput.files.length > 0)   ? healthInput.files[0]   : null;
    var backupFile = (backupInput   && backupInput.files.length > 0)   ? backupInput.files[0]   : null;
    var corruption = corruptionEl ? corruptionEl.value : '';

    runBtn.disabled  = true;
    runBtn.innerHTML = '<span class="spin">\u27F3</span> Running...';

    var fetchOptions = { method: 'POST' };

    if (file) {
      var formData = new FormData();
      formData.append('file', file);
      formData.append('architecture', arch.toUpperCase());
      formData.append('corruption_type', corruption);
      if (healthFile) {
        formData.append('health_metrics_file', healthFile);
      }
      if (backupFile) {
        formData.append('backup_file', backupFile);
      }
      if (replicasInput && replicasInput.files.length > 0) {
        for (var i = 0; i < replicasInput.files.length; i++) {
          formData.append('replica_files', replicasInput.files[i]);
        }
      }
      fetchOptions.body = formData;
    } else {
      fetchOptions.headers = { 'Content-Type': 'application/json' };
      fetchOptions.body = JSON.stringify({ architecture: arch.toUpperCase(), corruption_type: corruption });
    }

    fetch('/simulate', fetchOptions)
      .then(function (response) {
        if (!response.ok) { return response.json().then(function (e) { throw new Error(e.error || 'Server error'); }); }
        return response.json();
      })
      .then(function (data) {
        if (data.error) { showToast('Pipeline error: ' + data.error); return; }
        updatePredictor(arch, data);
      })
      .catch(function (err) { showToast('Simulation error: ' + err.message); })
      .finally(function () {
        runBtn.disabled  = false;
        runBtn.innerHTML = '\u25B6 Run Pipeline';
      });
  }

  document.addEventListener('DOMContentLoaded', function () {
    document.getElementById('tlc-run-btn').addEventListener('click', function () { runSimulation('tlc'); });
    document.getElementById('qlc-run-btn').addEventListener('click', function () { runSimulation('qlc'); });
  });

})();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=os.getenv("FLASK_DEBUG", "false").lower() == "true")