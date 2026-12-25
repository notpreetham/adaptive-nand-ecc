# AI Error-Correcting Storage — DNA-Inspired ECC for TLC/QLC NAND Flash

A Flask web application and modular Python error-correction package that pairs Random Forest drive-health prediction with bio-inspired, multi-tier ECC repair strategies for simulated TLC (3-bit/cell) and QLC (4-bit/cell) NAND flash storage.

## Overview

1. **Drive Health Risk Prediction (`ml/`)**
   - Extracts and normalizes 8 S.M.A.R.T.-style telemetry features (`write_cycles`, `noise_level`, `retention_age`, `previous_corrections`, `reallocated_sectors`, `uncorrectable_errors`, `total_reads`, `health_score`).
   - Runs architecture-specific Random Forest classifiers loaded from `models/` with LRU caching to output a failure probability (`risk_score`) and recommended repair tier.
2. **DNA-Inspired ECC Pipeline (`ecc/`)**
   - **Encode -> Corrupt -> Repair -> Measure** pipeline across Hamming(7,4), Reed-Solomon, LDPC, BCH, Homologous Recombination (3-way TMR), and Excision Repair (backup-assisted).
   - **Fail-truthful evaluation:** No synthetic fallback returns original payload data on decode failure; uncorrectable errors and missing replicas truthfully report corrupted bytes and actual recovery percentages.
3. **Interactive Web Dashboard (`app.py`, `templates/`, `static/`)**
   - Flask serves `templates/index.html` with extracted `static/css/style.css` and `static/js/app.js`.
   - Supports TLC and QLC simulation tabs, optional file upload, health-metrics CSV upload (with scientific-notation parsing via `_parse_float`), backup/replica uploads, corruption-mode selection, hex/text previews, cell voltage level tables, and byte-level recovery/integrity metrics.

### Recommendation Routing

| Risk Score | AI Recommendation | Mapped Strategy (`app.py`) |
|---|---|---|
| `<= 0.15` | Proofreading | `mismatch` (Hamming 7,4) |
| `<= 0.30` | Hamming | `mismatch` (Hamming 7,4) |
| `<= 0.50` | Excision Repair | `excision` (backup-assisted) |
| `<= 0.70` | LDPC / Reed-Solomon | `rs` (Reed-Solomon) |
| `<= 0.85` | Homologous Recombination | `homologous` (3-way TMR / replicas) |
| `> 0.85` | Migrate Block | `apoptosis` (block retirement) |

---

## Project Structure

```text
.
├── app.py                        # Flask web app, /simulate API, renders templates/index.html
├── templates/
│   └── index.html                # Dashboard HTML template
├── static/
│   ├── css/
│   │   └── style.css             # Dashboard stylesheet
│   └── js/
│       └── app.js                # Dashboard client-side logic
├── ecc/
│   ├── __init__.py
│   ├── ecc_service.py            # Unified encode / inject_error / repair service (logging-enabled)
│   ├── dna_engine.py             # DNARepair engine orchestrating all ECC codecs & TMR
│   ├── hamming.py                # Hamming (7,4) ECC encoder / decoder
│   ├── rs_ecc.py                 # Reed-Solomon GF(256) ECC (reedsolo, nsym=32, t=16 bytes)
│   ├── ldpc_ecc.py               # LDPC soft-decision BPSK codec (pyldpc, n=256, k=129)
│   ├── bch_ecc.py                # BCH(15,7) ECC (galois, t=2 bits per block)
│   ├── crc.py                    # CRC-8 / CRC-32 checksum utilities
│   └── errors.py                 # NAND error injector (bit flips, burst, retention, neighbor)
├── ml/
│   ├── __init__.py
│   ├── predict.py                # Risk predictor with LRU-cached model/scaler loading
│   ├── features.py               # NumPy feature extraction & StandardScaler normalization
│   ├── dataset.py                # Synthetic TLC training dataset generator
│   ├── qlc_dataset.py            # Synthetic QLC training dataset generator
│   ├── train.py                  # TLC Random Forest training script
│   └── train_qlc.py              # QLC Random Forest training script
├── simulator/
│   ├── __init__.py
│   ├── nand.py                   # Standalone NAND block/page/cell simulation
│   ├── block.py                  # Block abstraction used by nand.py
│   ├── page.py                   # Page abstraction used by block.py
│   ├── cell.py                   # Cell abstraction used by page.py
│   ├── health.py                 # Cycle-based block health helper
│   ├── mapper.py                 # File-to-page location mapper
│   ├── demo.py                   # Standalone demo script reading data/samples/sample.txt
│   └── tlc_visualizer.py         # Console TLC voltage-state visualizer
├── models/
│   ├── tlc_rf_model.pkl          # Trained TLC Random Forest model (12.13 MB)
│   ├── tlc_scaler.pkl            # Fitted TLC StandardScaler
│   ├── qlc_rf_model.pkl          # Trained QLC Random Forest model (0.65 MB)
│   └── qlc_scaler.pkl            # Fitted QLC StandardScaler
├── data/
│   ├── samples/
│   │   ├── demo_drive.csv        # Sample drive telemetry CSV
│   │   ├── healthy.csv           # Sample healthy TLC telemetry CSV
│   │   ├── stressed.csv          # Sample stressed TLC telemetry CSV
│   │   ├── fatal.csv             # Sample fatal TLC telemetry CSV
│   │   ├── qlc_healthy.csv       # Sample healthy QLC telemetry CSV
│   │   ├── qlc_warning.csv       # Sample warning QLC telemetry CSV
│   │   ├── qlc_fatal.csv         # Sample fatal QLC telemetry CSV
│   │   └── sample.txt            # Sample input text for simulator/demo.py
│   └── training/
│       └── qlc_training_data.csv # QLC training dataset (0.38 MB; TLC CSV is gitignored)
├── tests/
│   ├── __init__.py
│   ├── test_system.py            # Integration verification (ML -> strategy_map -> ECC)
│   ├── custom_test.py            # Edge-case predictor checks
│   └── test_api.py               # Manual HTTP smoke test against localhost:5000/simulate
├── requirements.txt              # Pinned runtime & training dependencies
├── .gitignore                    # Python, venv, IDE, OS, temp-file, and dataset ignores
└── README.md                     # Project documentation
```

---

## Setup & Usage

Requires **Python 3.12+** (tested on Python 3.12.10).

```bash
# 1. Create and activate a virtual environment
python -m venv .venv

# Windows (PowerShell)
.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the web dashboard (http://127.0.0.1:5000)
python app.py

# Optional: enable Flask debug mode locally
# PowerShell: $env:FLASK_DEBUG="true"; python app.py
# Bash:       FLASK_DEBUG=true python app.py
```

### Tests, Demos & Training

```bash
# Integration test (works as a module or directly)
python -m tests.test_system
python tests/test_system.py

# Edge-case ML predictor checks
python -m tests.custom_test

# Standalone NAND flash simulator demo
python -m simulator.demo

# Manual HTTP smoke test (run while app.py is running)
python -m tests.test_api

# Regenerate datasets & retrain models
python -m ml.dataset      # writes data/training/processed_training_data.csv (gitignored)
python -m ml.train        # saves models/tlc_rf_model.pkl & models/tlc_scaler.pkl
python -m ml.qlc_dataset  # writes data/training/qlc_training_data.csv
python -m ml.train_qlc    # saves models/qlc_rf_model.pkl & models/qlc_scaler.pkl
```

---

## ECC Strategies & Verified Results

Measured live end-to-end through `ECCService` (`encode_for_strategy` -> `inject_error` -> `repair`) on Python 3.12.10 with a 55-byte payload (`b"RVCE Experiential Learning End-to-End ECC Test Payload!"`, fixed seeds `random.seed(42)` and `np.random.seed(42)`):

| Strategy | Underlying Mechanism | Error Mode | Encoded | Damaged | Unrecovered | Recovery | Byte OK | Bit OK |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `mismatch` | Hamming (7,4) | `bit_flips` (BER 5%) | 97 B | 30 B | 1 B | 96.7% | 98.2% | 99.3% |
| `mismatch` | Hamming (7,4) | `retention` | 97 B | 2 B | 0 B | 100.0% | 100.0% | 100.0% |
| `rs` | Reed-Solomon (`nsym=32`, `t=16 B`) | `burst` (8 B) | 87 B | 8 B | 0 B | 100.0% | 100.0% | 100.0% |
| `rs` | Reed-Solomon (`nsym=32`, `t=16 B`) | `retention` | 87 B | 2 B | 0 B | 100.0% | 100.0% | 100.0% |
| `rs` | Reed-Solomon (`nsym=32`, `t=16 B`) | `bit_flips` (25 B > `t=16`) | 87 B | 25 B | 48 B | 0.0% | 12.7% | 37.0% |
| `ldpc` | LDPC (`n=256`, `k=129`, BPSK) | `bit_flips` (sigma `0.10`) | 128 B\* | 0 B\* | 0 B | 100.0% | 100.0% | 100.0% |
| `ldpc` | LDPC (`n=256`, `k=129`, BPSK) | `burst` (10 sym, sigma `0.5`) | 128 B\* | 1 B\* | 0 B | 100.0% | 100.0% | 100.0% |
| `ldpc` | LDPC (`n=256`, `k=129`, BPSK) | `retention` (sigma `0.15`) | 128 B\* | 0 B\* | 0 B | 100.0% | 100.0% | 100.0% |
| `ldpc` | LDPC (`n=256`, `k=129`, BPSK) | `neighbor` (sigma `0.12`) | 128 B\* | 0 B\* | 0 B | 100.0% | 100.0% | 100.0% |
| `bch` | BCH(15,7) via `galois` (`t=2 bits`) | `retention` | 119 B | 1 B | 0 B | 100.0% | 100.0% | 100.0% |
| `bch` | BCH(15,7) via `galois` (`t=2 bits`) | `neighbor` (`^= 0b00110011`) | 119 B | 6 B | 7 B | 0.0% | 87.3% | 97.0% |
| `bch` | BCH(15,7) via `galois` (`t=2 bits`) | `bit_flips` (BER 5%) | 119 B | 34 B | 2 B | 94.1% | 96.4% | 99.5% |
| `bch` | BCH(15,7) via `galois` (`t=2 bits`) | `burst` (8 B) | 119 B | 8 B | 4 B | 50.0% | 92.7% | 92.7% |
| `homologous` | 3-way TMR majority voting | `burst` (8 B) | 165 B | 8 B | 0 B | 100.0% | 100.0% | 100.0% |
| `homologous` | 3-way TMR majority voting | `bit_flips` (BER 5%) | 165 B | 55 B | 3 B | 94.5% | 94.5% | 99.3% |
| `excision` | Reference-backup bit excision | `bit_flips` (with backup) | 55 B | 18 B | 0 B | 100.0% | 100.0% | 100.0% |
| `excision` | Reference-backup bit excision | `bit_flips` (no backup) | 55 B | 16 B | 16 B | 0.0% | 70.9% | 95.9% |

*\*LDPC transmits continuous floating-point BPSK signals (`768` floats for a 55-byte payload). Encoded/damaged byte counts reflect hard-decision sign-bit packing; soft Gaussian noise below the sign-flip threshold produces `0 B` hard flips.*

Direct `BCHCodec.introduce_random_errors(num_errors=2)` also recovered **100.0%** identically on the 119-byte codeword. `rs` + `bit_flips` (25 corrupted bytes) and `bch` + `burst`/`neighbor` reflect genuine algebraic correction limits (`t=16 bytes` for RS, `t=2 bits` per 15-bit block for BCH).

---

## Known Notes

- **Training dataset (`.gitignore`):** `data/training/processed_training_data.csv` (~36.6 MB) is kept locally but excluded from Git. Regenerate it with `python -m ml.dataset` before running `python -m ml.train`.
- **BCH warm-up:** The first time `galois.BCH(15, 7)` initializes, `numba` JIT-compiles finite-field routines (expect a one-time delay of ~15–30 s).
- **`galois` optionality:** If `galois` is omitted in a custom environment, `BCHCodec.__init__` raises `RuntimeError("galois package is required for BCH codec")` and `DNARepair` gracefully disables BCH while keeping the other codecs operational.
