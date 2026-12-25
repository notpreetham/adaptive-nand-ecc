# --- FILENAME: dna_engine.py ---

from collections import Counter

# (Fixed relative imports to absolute imports)
from hamming import Hamming
from crc import CRC

# (Safe imports to prevent module crashes)
try:
    from bch_ecc import BCHCodec
except ImportError:
    BCHCodec = None

try:
    from ldpc_ecc import LDPCCodec
except ImportError:
    LDPCCodec = None

try:
    from rs_ecc import ReedSolomonECC
except ImportError:
    ReedSolomonECC = None


class DNARepair:
    """
    ============================================================================
    BIO-INSPIRED DNA REPAIR ENGINE
    ============================================================================
    """

    # =========================================================================
    # INITIALIZATION
    # =========================================================================

    def __init__(self):

        self.repair_log = []
        print("\n[DNARepair] Initializing repair engine...\n")

        # ---------------------------------------------------------------------
        # BCH
        # ---------------------------------------------------------------------
        try:
            if BCHCodec is None:
                raise RuntimeError("BCHCodec module missing.")
            self.bch_codec = BCHCodec(n=15, k=7)
            print("[OK] BCH codec initialized")
        except Exception as e:
            self.bch_codec = None
            print(f"[ERROR] BCH init failed: {e}")

        # ---------------------------------------------------------------------
        # LDPC
        # ---------------------------------------------------------------------
        try:
            if LDPCCodec is None:
                raise RuntimeError("pyldpc is missing or incompatible. Running without LDPC.")
            self.ldpc_codec = LDPCCodec(n=256, d_v=2, d_c=4, snr=30)
            print("[OK] LDPC codec initialized")
        except Exception as e:
            self.ldpc_codec = None
            print(f"[WARNING] LDPC bypassed: {e}")

        # ---------------------------------------------------------------------
        # REED SOLOMON
        # ---------------------------------------------------------------------
        try:
            if ReedSolomonECC is None:
                raise RuntimeError("ReedSolomonECC module missing.")
            self.rs_codec = ReedSolomonECC(ecc_symbols=32, n_max=255)
            print("[OK] Reed-Solomon codec initialized")
        except Exception as e:
            self.rs_codec = None
            print(f"[ERROR] RS init failed: {e}")

        print("\n[DNARepair] Engine ready.\n")

    # =========================================================================
    # BIT UTILITIES
    # =========================================================================

    def bytes_to_bits(self, data: bytes):
        bits = []
        for byte in data:
            for i in range(7, -1, -1):
                bits.append((byte >> i) & 1)
        return bits

    def bits_to_bytes(self, bits):
        bits = [int(b) for b in bits]
        while len(bits) % 8 != 0:
            bits.append(0)
        output = bytearray()
        for i in range(0, len(bits), 8):
            byte = 0
            for j in range(8):
                byte = (byte << 1) | bits[i + j]
            output.append(byte)
        return bytes(output)

    # =========================================================================
    # MISMATCH REPAIR (HAMMING)
    # =========================================================================

    def mismatch_repair(self, corrupted_data: bytes):
        # THE FIX: We use decode_data instead of repair_data so it strips the parity 
        # bits off and gives you back pure, readable text!
        repaired = Hamming.decode_data(corrupted_data)

        self.repair_log.append("Mismatch repair (Hamming) applied")
        return repaired

    # =========================================================================
    # EXCISION REPAIR
    # =========================================================================

    def excision_repair(self, damaged_data: bytes, backup_data: bytes):
        if backup_data is None:
            self.repair_log.append("Excision skipped (no backup)")
            return damaged_data

        if len(damaged_data) != len(backup_data):
            self.repair_log.append("Excision skipped (length mismatch)")
            return damaged_data

        damaged_bits = self.bytes_to_bits(damaged_data)
        backup_bits = self.bytes_to_bits(backup_data)
        repaired_bits = []
        repaired_count = 0

        for i in range(len(damaged_bits)):
            if damaged_bits[i] != backup_bits[i]:
                repaired_bits.append(backup_bits[i])
                repaired_count += 1
            else:
                repaired_bits.append(damaged_bits[i])

        self.repair_log.append(f"Excision repair fixed {repaired_count} bits")
        return self.bits_to_bytes(repaired_bits)

    # =========================================================================
    # HOMOLOGOUS RECOMBINATION
    # =========================================================================

    def homologous_recombination(self, replicas):
        if not replicas:
            self.repair_log.append("Homologous recombination skipped (no replicas)")
            return None

        min_len = min(len(r) for r in replicas)
        replicas = [r[:min_len] for r in replicas]
        bit_replicas = []

        for replica in replicas:
            bit_replicas.append(self.bytes_to_bits(replica))

        repaired_bits = []
        total_bits = len(bit_replicas[0])

        for i in range(total_bits):
            votes = []
            for replica in bit_replicas:
                votes.append(replica[i])
            majority_bit = Counter(votes).most_common(1)[0][0]
            repaired_bits.append(majority_bit)

        self.repair_log.append("Homologous recombination applied")
        return self.bits_to_bytes(repaired_bits)

    # =========================================================================
    # CRC PROOFREADING
    # =========================================================================

    def proofread(self, data, checksum):
        valid = CRC.verify(data, checksum)
        self.repair_log.append(f"CRC verification: {'PASS' if valid else 'FAIL'}")
        return valid

    # =========================================================================
    # APOPTOSIS
    # =========================================================================

    def apoptosis(self, block_id, nand_object=None):
        if nand_object and hasattr(nand_object, "mark_block_bad"):
            nand_object.mark_block_bad(block_id)
        self.repair_log.append(f"Apoptosis: block {block_id} retired")
        return True

    # =========================================================================
    # BCH REPAIR
    # =========================================================================

    def bch_repair(self, corrupted_encoded_data, metadata):
        if self.bch_codec is None:
            raise RuntimeError("BCH codec not initialized")
        repaired = self.bch_codec.decode(corrupted_encoded_data, metadata)
        self.repair_log.append("BCH repair applied")
        return repaired

    # =========================================================================
    # LDPC REPAIR
    # =========================================================================

    def ldpc_repair(self, corrupted_signal, metadata):
        if self.ldpc_codec is None:
            raise RuntimeError("LDPC codec not initialized")

        repaired = self.ldpc_codec.decode(corrupted_signal, metadata)

        # If decoder returns bits/array, convert back to bytes
        if repaired is None:
            return None

        try:
            import numpy as np
            if isinstance(repaired, np.ndarray):
                repaired = repaired.flatten().astype(int).tolist()
                repaired = self.bits_to_bytes(repaired)
        except Exception:
            pass

        self.repair_log.append("LDPC repair applied")
        return repaired

    # =========================================================================
    # REED-SOLOMON REPAIR
    # =========================================================================

    def rs_repair(self, corrupted_encoded_data, metadata):
        if self.rs_codec is None:
            raise RuntimeError("RS codec not initialized")
        repaired = self.rs_codec.decode(corrupted_encoded_data, metadata)
        self.repair_log.append("Reed-Solomon repair applied")
        return repaired

    # =========================================================================
    # UNIFIED ENCODE API
    # =========================================================================

    def encode_data(self, data: bytes, strategy: str = "auto", num_replicas: int = 3):
        """
        Encode raw bytes according to the requested ECC / DNA-repair strategy.

        Returns:
            (encoded_data, metadata) where metadata always includes "ecc_type"
            and all codec-specific parameters required for decoding.
        """
        strategy = (strategy or "auto").lower()

        if strategy == "auto":
            strategy = "mismatch"

        if strategy in ("mismatch", "hamming"):
            encoded = Hamming.encode_data(data)
            return encoded, {"ecc_type": "mismatch"}

        if strategy == "rs":
            if self.rs_codec is None:
                raise RuntimeError("RS codec not initialized")
            encoded, meta = self.rs_codec.encode(data)
            meta["ecc_type"] = "rs"
            return encoded, meta

        if strategy == "ldpc":
            if self.ldpc_codec is None:
                raise RuntimeError("LDPC codec not initialized")
            encoded_signal, meta = self.ldpc_codec.encode(data)
            meta["ecc_type"] = "ldpc"
            return encoded_signal, meta

        if strategy == "bch":
            if self.bch_codec is None:
                raise RuntimeError("BCH codec not initialized")
            encoded, meta = self.bch_codec.encode(data)
            meta["ecc_type"] = "bch"
            return encoded, meta

        if strategy == "homologous":
            count = max(3, int(num_replicas))
            if count % 2 == 0:
                count += 1  # Odd count avoids majority-vote ties
            encoded = bytes(data) * count
            return encoded, {
                "ecc_type": "homologous",
                "replica_count": count,
                "replica_length": len(data),
            }

        # excision, apoptosis, none, or unknown strategies store raw bytes as-is
        return data, {"ecc_type": strategy}

    def _extract_replicas(self, corrupted_data, metadata=None, replicas=None):
        """Return explicit replicas or split concatenated TMR replicas from encoded bytes."""
        if replicas:
            return replicas
        if isinstance(metadata, dict):
            r_count = metadata.get("replica_count", 0)
            r_len = metadata.get("replica_length", 0)
            if isinstance(corrupted_data, (bytes, bytearray)) and r_count > 0 and r_len > 0:
                chunks = [
                    bytes(corrupted_data[i * r_len:(i + 1) * r_len])
                    for i in range(r_count)
                ]
                valid_chunks = [c for c in chunks if len(c) == r_len]
                if valid_chunks:
                    return valid_chunks
        return None

    # =========================================================================
    # AUTO AI ECC SELECTION
    # =========================================================================

    def auto_repair(self, corrupted_data, metadata=None, backup_data=None, replicas=None):

        # If backup exists -> Excision repair
        if backup_data is not None:
            self.repair_log.append("AUTO selected: Excision repair")
            return self.excision_repair(corrupted_data, backup_data)

        # If replicas exist (explicit or encoded TMR) -> Homologous recombination
        effective_replicas = self._extract_replicas(corrupted_data, metadata, replicas)
        if effective_replicas is not None:
            self.repair_log.append("AUTO selected: Homologous recombination")
            return self.homologous_recombination(effective_replicas)

        # ECC TYPE BASED
        if metadata:
            ecc_type = metadata.get("ecc_type", "").lower()

            if ecc_type == "rs":
                self.repair_log.append("AUTO selected: Reed-Solomon")
                return self.rs_repair(corrupted_data, metadata)
            elif ecc_type == "ldpc":
                self.repair_log.append("AUTO selected: LDPC")
                return self.ldpc_repair(corrupted_data, metadata)
            elif ecc_type == "bch":
                self.repair_log.append("AUTO selected: BCH")
                return self.bch_repair(corrupted_data, metadata)

        # Default fallback
        self.repair_log.append("AUTO fallback: Hamming mismatch repair")
        return self.mismatch_repair(corrupted_data)
    
    # =========================================================================
    # MAIN ENGINE API
    # =========================================================================

    def repair_data(self, corrupted_data, strategy="auto", metadata=None, backup_data=None, replicas=None):
        strategy = (strategy or "auto").lower()

        if strategy in ("mismatch", "hamming"):
            return self.mismatch_repair(corrupted_data)
        elif strategy == "excision":
            return self.excision_repair(corrupted_data, backup_data)
        elif strategy == "homologous":
            effective_replicas = self._extract_replicas(corrupted_data, metadata, replicas)
            return self.homologous_recombination(effective_replicas)
        elif strategy == "bch":
            return self.bch_repair(corrupted_data, metadata)
        elif strategy == "ldpc":
            return self.ldpc_repair(corrupted_data, metadata)
        elif strategy == "rs":
            return self.rs_repair(corrupted_data, metadata)
        elif strategy == "auto":
            return self.auto_repair(corrupted_data, metadata, backup_data, replicas)
        else:
            self.repair_log.append(f"Unknown strategy: {strategy}")
            return corrupted_data

    # =========================================================================
    # GET & CLEAR LOGS
    # =========================================================================

    def get_repair_log(self):
        return self.repair_log

    def clear_logs(self):
        self.repair_log = []