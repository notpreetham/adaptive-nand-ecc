# bio_repair/rs_ecc.py

# =============================================================================
# RESEARCH-GRADE REED-SOLOMON ECC ENGINE
# =============================================================================
#
# INSTALLATION
# -----------------------------------------------------------------------------
# pip install reedsolo numpy
#
# FEATURES
# -----------------------------------------------------------------------------
# ✔ Real Reed-Solomon ECC
# ✔ GF(256) finite field arithmetic
# ✔ Burst-error correction
# ✔ Random byte-error correction
# ✔ Erasure decoding
# ✔ NAND flash compatible
# ✔ TLC / QLC compatible
# ✔ DNA repair engine compatible
# ✔ Automatic chunking
#
# =============================================================================

import numpy as np

from reedsolo import (
    RSCodec as ReedSoloCodec,
    ReedSolomonError
)


class ReedSolomonECC:

    # =========================================================================
    # INITIALIZATION
    # =========================================================================

    def __init__(
        self,
        ecc_symbols=32,
        n_max=255
    ):

        """
        PARAMETERS
        ----------
        ecc_symbols:
            Number of Reed-Solomon parity bytes.

            Correctable byte errors:
                t = ecc_symbols // 2

        n_max:
            Maximum codeword size.
            Standard GF(256) RS uses 255.
        """

        self.ecc_symbols = ecc_symbols

        self.n_max = n_max

        # ---------------------------------------------------------------------
        # REAL REED-SOLOMON CODEC
        # ---------------------------------------------------------------------

        self.codec = ReedSoloCodec(
            nsym=ecc_symbols
        )

        # ---------------------------------------------------------------------
        # MESSAGE LENGTH
        # ---------------------------------------------------------------------

        self.k = (
            self.n_max
            - self.ecc_symbols
        )

    # =========================================================================
    # BYTES → BITS
    # =========================================================================

    def bytes_to_bits(
        self,
        data: bytes
    ):

        bits = []

        for byte in data:

            for i in range(7, -1, -1):

                bits.append(
                    (byte >> i) & 1
                )

        return bits

    # =========================================================================
    # BITS → BYTES
    # =========================================================================

    def bits_to_bytes(
        self,
        bits
    ):

        bits = [int(b) for b in bits]

        while len(bits) % 8 != 0:

            bits.append(0)

        output = bytearray()

        for i in range(0, len(bits), 8):

            byte = 0

            for j in range(8):

                byte = (
                    (byte << 1)
                    | bits[i + j]
                )

            output.append(byte)

        return bytes(output)

    # =========================================================================
    # ENCODING
    # =========================================================================

    def encode(
        self,
        data: bytes
    ):

        """
        Encode raw bytes using real Reed-Solomon ECC.
        """

        # ---------------------------------------------------------------------
        # ENSURE BYTE FORMAT
        # ---------------------------------------------------------------------

        if isinstance(data, str):

            data = data.encode("utf-8")

        elif not isinstance(
            data,
            (bytes, bytearray)
        ):

            data = bytes(data)

        # ---------------------------------------------------------------------
        # STORE ORIGINAL SIZE
        # ---------------------------------------------------------------------

        original_length = len(data)

        # ---------------------------------------------------------------------
        # REAL RS ENCODING
        # ---------------------------------------------------------------------

        encoded = self.codec.encode(data)

        metadata = {

            "original_length":
                original_length,

            "ecc_symbols":
                self.ecc_symbols
        }

        return bytes(encoded), metadata

    # =========================================================================
    # RANDOM BYTE ERRORS
    # =========================================================================

    def introduce_random_errors(
        self,
        data: bytes,
        num_errors=4
    ):

        """
        Inject random byte corruption.
        """

        corrupted = bytearray(data)

        if len(corrupted) == 0:

            return bytes(corrupted)

        num_errors = min(
            num_errors,
            len(corrupted)
        )

        indices = np.random.choice(
            len(corrupted),
            size=num_errors,
            replace=False
        )

        for idx in indices:

            corrupted[idx] ^= 0xFF

        return bytes(corrupted)

    # =========================================================================
    # BURST ERRORS
    # =========================================================================

    def introduce_burst_errors(
        self,
        data: bytes,
        burst_length=8
    ):

        """
        Inject NAND-style burst corruption.
        """

        corrupted = bytearray(data)

        if len(corrupted) == 0:

            return bytes(corrupted)

        burst_length = min(
            burst_length,
            len(corrupted)
        )

        start = np.random.randint(
            0,
            len(corrupted) - burst_length + 1
        )

        for i in range(
            start,
            start + burst_length
        ):

            corrupted[i] ^= 0xFF

        return bytes(corrupted)

    # =========================================================================
    # ERASURE POSITION GENERATION
    # =========================================================================

    def generate_erasures(
        self,
        data: bytes,
        erasure_probability=0.03
    ):

        """
        Simulate NAND reliability detection.
        """

        erasures = []

        for i in range(len(data)):

            if np.random.rand() < erasure_probability:

                erasures.append(i)

        return erasures

    # =========================================================================
    # DECODING
    # =========================================================================

    def decode(
        self,
        encoded_data: bytes,
        metadata,
        erase_pos=None
    ):

        """
        Decode and repair Reed-Solomon protected data.
        """

        try:

            # -------------------------------------------------------------
            # NORMAL OR ERASURE-AWARE DECODING
            # -------------------------------------------------------------

            if erase_pos is not None:

                decoded = self.codec.decode(
                    encoded_data,
                    erase_pos=erase_pos
                )

            else:

                decoded = self.codec.decode(
                    encoded_data
                )

            # -------------------------------------------------------------
            # HANDLE DIFFERENT reedsolo RETURN FORMATS
            # -------------------------------------------------------------

            if isinstance(decoded, tuple):

                corrected_msg = decoded[0]

            else:

                corrected_msg = decoded

            # -------------------------------------------------------------
            # RESTORE ORIGINAL SIZE
            # -------------------------------------------------------------

            original_length = metadata[
                "original_length"
            ]

            corrected_msg = corrected_msg[
                :original_length
            ]

            return bytes(corrected_msg)

        except ReedSolomonError as e:

            print("\n[RS DECODER FAILURE]")

            print(e)

            return None

    # =========================================================================
    # MAIN DNA REPAIR API
    # =========================================================================

    def repair_data(
        self,
        encoded_data: bytes,
        metadata,
        erase_pos=None
    ):

        """
        Main repair API used by DNARepair engine.
        """

        return self.decode(
            encoded_data,
            metadata,
            erase_pos
        )