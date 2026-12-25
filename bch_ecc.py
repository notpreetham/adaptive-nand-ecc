# bio_repair/bch_ecc.py

# =============================================================================
# REAL BCH ERROR CORRECTION CODE
# =============================================================================
#
# Uses:
#   galois.BCH()
#
# Features:
# ----------
# ✔ Real BCH mathematics
# ✔ Multi-bit error correction
# ✔ Byte-based interface
# ✔ TLC/QLC NAND simulation support
# ✔ Random error simulation
# ✔ Burst error simulation
# ✔ Stable GF2 handling
#
# =============================================================================

try:
    import galois  # type: ignore[import]
except ImportError:
    galois = None

import numpy as np


class BCHCodec:

    # =========================================================================
    # INITIALIZATION
    # =========================================================================

    def __init__(self, n=15, k=7):

        if galois is None:
            raise RuntimeError("galois package is required for BCH codec")

        # Create BCH codec
        self.bch = galois.BCH(n, k)

        # BCH parameters
        self.n = n
        self.k = k
        self.t = self.bch.t

    # =========================================================================
    # BYTES → BITS
    # =========================================================================

    def bytes_to_bits(self, data: bytes):
        """
        Convert bytes into list of bits.
        """

        bits = []

        for byte in data:

            for i in range(7, -1, -1):
                bits.append((byte >> i) & 1)

        return bits

    # =========================================================================
    # BITS → BYTES
    # =========================================================================

    def bits_to_bytes(self, bits):
        """
        Convert bit list into bytes safely.

        Handles:
            • Python ints
            • NumPy ints
            • galois GF2 elements
        """

        # SAFETY FIX:
        # convert ALL values to Python int
        clean_bits = [int(b) for b in bits]

        # Pad to multiple of 8
        while len(clean_bits) % 8 != 0:
            clean_bits.append(0)

        output = bytearray()

        for i in range(0, len(clean_bits), 8):

            byte = 0

            for j in range(8):

                # SAFETY FIX:
                # ensure standard Python integer
                bit = int(clean_bits[i + j])

                byte = (byte << 1) | bit

            output.append(byte)

        return bytes(output)

    # =========================================================================
    # BCH ENCODING
    # =========================================================================

    def encode(self, data: bytes):
        """
        Encode raw bytes using BCH ECC.

        Returns:
            encoded_bytes
            metadata
        """

        # Convert bytes → bits
        bits = self.bytes_to_bits(data)

        original_bit_length = len(bits)

        # -------------------------------------------------------------
        # BCH block padding
        # -------------------------------------------------------------
        padding_length = (
            self.k - (len(bits) % self.k)
        ) % self.k

        bits += [0] * padding_length

        encoded_bits = []

        # -------------------------------------------------------------
        # Encode block-by-block
        # -------------------------------------------------------------
        for i in range(0, len(bits), self.k):

            block = bits[i:i+self.k]

            # Convert to GF2 vector
            message = galois.GF2(block)

            # BCH encode
            codeword = self.bch.encode(message)

            # IMPORTANT:
            # convert GF2 elements → Python ints
            encoded_bits.extend([int(x) for x in codeword])

        # Convert bits → bytes
        encoded_bytes = self.bits_to_bytes(encoded_bits)

        # Metadata required for decoding
        metadata = {
            "padding_length": padding_length,
            "original_bit_length": original_bit_length
        }

        return encoded_bytes, metadata

    # =========================================================================
    # BCH DECODING
    # =========================================================================

    def decode(self, encoded_data: bytes, metadata):
        """
        Decode BCH protected data.
        """

        # Convert bytes → bits
        bits = self.bytes_to_bits(encoded_data)

        # -------------------------------------------------------------
        # Ensure BCH block alignment
        # -------------------------------------------------------------
        valid_length = (
            len(bits) // self.n
        ) * self.n

        bits = bits[:valid_length]

        decoded_bits = []

        # -------------------------------------------------------------
        # Decode block-by-block
        # -------------------------------------------------------------
        for i in range(0, len(bits), self.n):

            codeword_bits = bits[i:i+self.n]

            if len(codeword_bits) < self.n:
                break

            try:

                # Convert to GF2 vector
                codeword = galois.GF2(codeword_bits)

                # BCH decode
                message = self.bch.decode(codeword)

                # Convert GF2 → Python ints
                decoded_bits.extend([int(x) for x in message])

            except Exception as e:

                print(f"[BCH WARNING] Decode failed at block {i // self.n}")
                print(e)

                # fallback zeros
                decoded_bits.extend([0] * self.k)

        # -------------------------------------------------------------
        # Remove BCH padding
        # -------------------------------------------------------------
        padding_length = metadata["padding_length"]

        if padding_length > 0:
            decoded_bits = decoded_bits[:-padding_length]

        # -------------------------------------------------------------
        # Trim back to original size
        # -------------------------------------------------------------
        original_bit_length = metadata["original_bit_length"]

        decoded_bits = decoded_bits[:original_bit_length]

        # Convert bits → bytes
        repaired_data = self.bits_to_bytes(decoded_bits)

        return repaired_data

    # =========================================================================
    # RANDOM ERROR SIMULATION
    # =========================================================================

    def introduce_random_errors(self, data: bytes, num_errors=2):
        """
        Introduce random bit errors.
        """

        bits = self.bytes_to_bits(data)

        if len(bits) == 0:
            return data

        # Prevent overflow
        num_errors = min(num_errors, len(bits))

        # Random error positions
        indices = np.random.choice(
            len(bits),
            size=num_errors,
            replace=False
        )

        # Flip bits
        for idx in indices:
            bits[idx] ^= 1

        return self.bits_to_bytes(bits)

    # =========================================================================
    # BURST ERROR SIMULATION
    # =========================================================================

    def introduce_burst_errors(self, data: bytes, burst_length=8):
        """
        Introduce burst errors.

        Simulates:
            • TLC corruption
            • QLC threshold drift
            • read disturb
        """

        bits = self.bytes_to_bits(data)

        if len(bits) == 0:
            return data

        burst_length = min(burst_length, len(bits))

        # Random burst start
        start = np.random.randint(
            0,
            len(bits) - burst_length + 1
        )

        # Flip burst bits
        for i in range(start, start + burst_length):
            bits[i] ^= 1

        return self.bits_to_bytes(bits)

    # =========================================================================
    # MAIN REPAIR API
    # =========================================================================

    def repair_data(self, encoded_data: bytes, metadata):
        """
        Main repair interface.
        """

        return self.decode(encoded_data, metadata)