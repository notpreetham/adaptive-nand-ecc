# bio_repair/ldpc_ecc.py

# =============================================================================
# REAL LDPC ECC ENGINE
# =============================================================================

import numpy as np

from pyldpc import (
    make_ldpc,
    encode,
    decode,
    get_message
)


class LDPCCodec:

    # =========================================================================
    # INITIALIZATION
    # =========================================================================

    def __init__(
        self,
        n=256,
        d_v=2,
        d_c=4,
        snr=30
    ):

        self.n = n
        self.d_v = d_v
        self.d_c = d_c
        self.snr = snr

        # ---------------------------------------------------------------------
        # CREATE LDPC MATRICES
        # ---------------------------------------------------------------------

        try:

            self.H, self.G = make_ldpc(
                n,
                d_v,
                d_c,
                systematic=True,
                sparse=True
            )

        except Exception as e:

            raise RuntimeError(
                f"\n[LDPC ERROR]"
                f"\nCould not create LDPC matrices."
                f"\n{e}"
            )

        # ---------------------------------------------------------------------
        # IMPORTANT FIX
        #
        # Your pyldpc version returns:
        #
        # G shape = (n, k)
        #
        # Example:
        # G = (256, 129)
        #
        # So:
        #   n = 256
        #   k = 129
        # ---------------------------------------------------------------------

        self.k = self.G.shape[1]

        print("\n[LDPC MATRIX INFO]")
        print("H shape:", self.H.shape)
        print("G shape:", self.G.shape)
        print("Message bits k =", self.k)
        print("Codeword bits n =", self.n)

    # =========================================================================
    # BYTES -> BITS
    # =========================================================================

    def bytes_to_bits(self, data: bytes):

        bits = []

        for byte in data:

            for i in range(7, -1, -1):

                bits.append(
                    (byte >> i) & 1
                )

        return bits

    # =========================================================================
    # BITS -> BYTES
    # =========================================================================

    def bits_to_bytes(self, bits):

        bits = [int(x) for x in bits]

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
    # ENCODE
    # =========================================================================

    def encode(self, data: bytes):

        bits = self.bytes_to_bits(data)

        original_bit_length = len(bits)

        # ---------------------------------------------------------------------
        # PAD TO FIT MESSAGE SIZE
        # ---------------------------------------------------------------------

        padding_length = (
            self.k - (len(bits) % self.k)
        ) % self.k

        bits += [0] * padding_length

        encoded_signal = []

        # ---------------------------------------------------------------------
        # BLOCK ENCODING
        # ---------------------------------------------------------------------

        for i in range(0, len(bits), self.k):

            block = np.array(
                bits[i:i+self.k]
            )

            # SAFETY CHECK

            if len(block) != self.k:

                raise ValueError(
                    f"LDPC block size mismatch:"
                    f" expected {self.k}, got {len(block)}"
                )

            # REAL LDPC ENCODING

            codeword = encode(
                self.G,
                block,
                self.snr
            )

            encoded_signal.extend(codeword)

        encoded_signal = np.array(
            encoded_signal,
            dtype=float
        )

        metadata = {

            "padding_length":
                padding_length,

            "original_bit_length":
                original_bit_length
        }

        return encoded_signal, metadata

    # =========================================================================
    # GAUSSIAN NOISE
    # =========================================================================

    def introduce_noise(
        self,
        signal,
        noise_strength=0.10
    ):

        noise = (

            noise_strength *

            np.random.randn(
                len(signal)
            )
        )

        noisy_signal = (
            signal + noise
        )

        return noisy_signal

    # =========================================================================
    # BURST NOISE
    # =========================================================================

    def introduce_burst_noise(
        self,
        signal,
        burst_length=10,
        burst_strength=0.5
    ):

        noisy = signal.copy()

        if len(noisy) == 0:
            return noisy

        burst_length = min(
            burst_length,
            len(noisy)
        )

        start = np.random.randint(
            0,
            len(noisy) - burst_length
        )

        noisy[
            start:start+burst_length
        ] += (

            burst_strength *

            np.random.randn(
                burst_length
            )
        )

        return noisy

    # =========================================================================
    # DECODE
    # =========================================================================

    def decode(
        self,
        noisy_signal,
        metadata
    ):

        decoded_bits = []

        total_blocks = (
            len(noisy_signal) // self.n
        )

        # ---------------------------------------------------------------------
        # BLOCK DECODING
        # ---------------------------------------------------------------------

        for block_idx in range(total_blocks):

            start = block_idx * self.n

            end = start + self.n

            block = noisy_signal[start:end]

            try:

                # BELIEF PROPAGATION DECODING

                decoded_codeword = decode(
                    self.H,
                    block,
                    self.snr,
                    maxiter=300
                )

                # EXTRACT ORIGINAL MESSAGE

                message = get_message(
                    self.G,
                    decoded_codeword
                )

                decoded_bits.extend(
                    [int(x) for x in message]
                )

            except Exception as e:

                print(
                    f"\n[LDPC WARNING]"
                    f"\nDecode failed at block {block_idx}"
                )

                print(e)

                # FALLBACK

                decoded_bits.extend(
                    [0] * self.k
                )

        # ---------------------------------------------------------------------
        # REMOVE PADDING
        # ---------------------------------------------------------------------

        padding_length = metadata[
            "padding_length"
        ]

        if padding_length > 0:

            decoded_bits = decoded_bits[
                :-padding_length
            ]

        # ---------------------------------------------------------------------
        # RESTORE ORIGINAL SIZE
        # ---------------------------------------------------------------------

        original_bit_length = metadata[
            "original_bit_length"
        ]

        decoded_bits = decoded_bits[
            :original_bit_length
        ]

        # ---------------------------------------------------------------------
        # CONVERT BACK TO BYTES
        # ---------------------------------------------------------------------

        repaired_data = self.bits_to_bytes(
            decoded_bits
        )

        return repaired_data

    # =========================================================================
    # MAIN REPAIR API
    # =========================================================================

    def repair_data(
        self,
        noisy_signal,
        metadata
    ):

        return self.decode(
            noisy_signal,
            metadata
        )