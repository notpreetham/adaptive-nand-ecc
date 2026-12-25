# --- FILENAME: ecc_service.py ---
import logging
import random

logger = logging.getLogger(__name__)


def _is_empty(data) -> bool:
    """Safely check emptiness for both bytes-like objects and NumPy arrays."""
    return data is None or len(data) == 0


def _is_ndarray(data) -> bool:
    try:
        import numpy as np
        return isinstance(data, np.ndarray)
    except ImportError:
        return False


class ECCService:
    def __init__(self):
        try:
            from ecc.dna_engine import DNARepair
            self.engine = DNARepair()
        except Exception as e:
            logger.warning("DNARepair initialization failed: %s", e)
            self.engine = None

        try:
            from ecc.errors import ErrorInjector
            self.injector = ErrorInjector
        except Exception as e:
            logger.warning("ErrorInjector initialization failed: %s", e)
            self.injector = None

    def encode_for_strategy(self, data: bytes, strategy: str):
        if _is_empty(data):
            return b"", {}

        strategy_key = (strategy or "auto").lower()
        meta = {"ecc_type": strategy_key}

        if self.engine and hasattr(self.engine, "encode_data"):
            try:
                encoded_data, codec_meta = self.engine.encode_data(data, strategy_key)
                if isinstance(codec_meta, dict):
                    meta.update(codec_meta)
                return encoded_data, meta
            except Exception as e:
                logger.error("Encoding failed for strategy '%s': %s", strategy_key, e)
                return data, meta

        # Fallback when DNARepair engine failed to initialize
        if strategy_key in ("mismatch", "hamming"):
            try:
                from ecc.hamming import Hamming
                return Hamming.encode_data(data), meta
            except Exception as e:
                logger.error("Hamming encoding failed: %s", e)
                return data, meta

        logger.warning(
            "DNARepair engine unavailable; returning unencoded data for strategy '%s'",
            strategy_key,
        )
        return data, meta

    def inject_error(self, data, error_mode: str = "none"):
        if error_mode == "none" or _is_empty(data):
            return data

        # LDPC produces a continuous float signal (NumPy ndarray); inject analog noise.
        if _is_ndarray(data):
            ldpc_codec = getattr(self.engine, "ldpc_codec", None) if self.engine else None
            try:
                if ldpc_codec is not None:
                    if error_mode == "bit_flips":
                        return ldpc_codec.introduce_noise(data, noise_strength=0.10)
                    elif error_mode == "burst":
                        return ldpc_codec.introduce_burst_noise(
                            data, burst_length=10, burst_strength=0.5
                        )
                    elif error_mode == "retention":
                        return ldpc_codec.introduce_noise(data, noise_strength=0.15)
                    elif error_mode == "neighbor":
                        return ldpc_codec.introduce_noise(data, noise_strength=0.12)
            except Exception as e:
                logger.warning("LDPC signal noise injection failed (%s): %s", error_mode, e)

            import numpy as np
            return data + 0.10 * np.random.randn(len(data))

        if self.injector:
            try:
                if error_mode == "bit_flips":
                    return self.injector.random_bit_flips(data, 0.05)
                elif error_mode == "burst":
                    return self.injector.burst_error(data, 8, 1.0)
                elif error_mode == "retention":
                    return self.injector.retention_corruption(data, 365, 0.1)
                elif error_mode == "neighbor":
                    return self.injector.neighbor_interference(data, 0.05)
            except Exception as e:
                logger.warning("Specific error injection failed (%s): %s", error_mode, e)

        # Fallback physical noise generator if injector fails or is missing
        corrupted = bytearray(data)
        for i in range(len(corrupted)):
            if random.random() < 0.15:
                corrupted[i] ^= 0xFF
        return bytes(corrupted)

    def repair(self, corrupted_data, strategy: str = "auto", metadata=None, backup_data=None, replicas=None):
        if _is_empty(corrupted_data):
            return b""

        strategy_key = (strategy or "auto").lower()

        if self.engine:
            try:
                repaired = self.engine.repair_data(
                    corrupted_data, strategy_key, metadata, backup_data, replicas
                )
                if repaired is not None:
                    return repaired
                logger.warning(
                    "Repair returned no output for strategy '%s' (e.g., missing replicas or uncorrectable errors).",
                    strategy_key,
                )
            except Exception as e:
                logger.error("Mathematical repair failed for strategy '%s': %s", strategy_key, e)
        else:
            logger.warning("DNARepair engine unavailable; cannot repair data for strategy '%s'.", strategy_key)

        return corrupted_data
