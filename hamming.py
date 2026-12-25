# bio_repair/hamming.py

# =============================================================================
# HAMMING (7,4) ECC IMPLEMENTATION
# =============================================================================

class Hamming:

    # =========================================================================
    # ENCODE 4 BITS -> 7 BITS
    # =========================================================================

    @staticmethod
    def encode_4bits(bits):

        d1, d2, d3, d4 = bits

        p1 = d1 ^ d2 ^ d4
        p2 = d1 ^ d3 ^ d4
        p3 = d2 ^ d3 ^ d4

        return [
            p1,
            p2,
            d1,
            p3,
            d2,
            d3,
            d4
        ]

    # =========================================================================
    # DECODE + REPAIR 7 BITS
    # =========================================================================

    @staticmethod
    def decode_7bits(bits):

        bits = bits.copy()

        p1, p2, d1, p3, d2, d3, d4 = bits

        c1 = p1 ^ d1 ^ d2 ^ d4
        c2 = p2 ^ d1 ^ d3 ^ d4
        c3 = p3 ^ d2 ^ d3 ^ d4

        error_pos = (
            c1 * 1 +
            c2 * 2 +
            c3 * 4
        )

        # ---------------------------------------------------------------------
        # FIX SINGLE BIT ERROR
        # ---------------------------------------------------------------------

        if error_pos != 0:

            bits[error_pos - 1] ^= 1

        return [
            bits[2],
            bits[4],
            bits[5],
            bits[6]
        ]

    # =========================================================================
    # BYTE -> BITS
    # =========================================================================

    @staticmethod
    def byte_to_bits(byte):

        return [

            (byte >> i) & 1

            for i in range(8)
        ]

    # =========================================================================
    # BITS -> BYTE
    # =========================================================================

    @staticmethod
    def bits_to_byte(bits):

        value = 0

        for i, bit in enumerate(bits):

            value |= (bit << i)

        return value

    # =========================================================================
    # ENCODE FULL DATA
    # =========================================================================

    @staticmethod
    def encode_data(data: bytes):

        encoded_bits = []

        for byte in data:

            bits = Hamming.byte_to_bits(byte)

            first_half = bits[:4]
            second_half = bits[4:]

            encoded_bits.extend(
                Hamming.encode_4bits(first_half)
            )

            encoded_bits.extend(
                Hamming.encode_4bits(second_half)
            )

        # ---------------------------------------------------------------------
        # BITS -> BYTES
        # ---------------------------------------------------------------------

        result = bytearray()

        for i in range(0, len(encoded_bits), 8):

            chunk = encoded_bits[i:i+8]

            while len(chunk) < 8:

                chunk.append(0)

            result.append(
                Hamming.bits_to_byte(chunk)
            )

        return bytes(result)

    # =========================================================================
    # DECODE FULL DATA
    # =========================================================================

    @staticmethod
    def decode_data(data: bytes):

        bits = []

        for byte in data:

            bits.extend(
                Hamming.byte_to_bits(byte)
            )

        decoded_bits = []

        for i in range(0, len(bits), 7):

            chunk = bits[i:i+7]

            if len(chunk) < 7:
                continue

            decoded_bits.extend(
                Hamming.decode_7bits(chunk)
            )

        # ---------------------------------------------------------------------
        # BITS -> BYTES
        # ---------------------------------------------------------------------

        result = bytearray()

        for i in range(0, len(decoded_bits), 8):

            chunk = decoded_bits[i:i+8]

            while len(chunk) < 8:

                chunk.append(0)

            result.append(
                Hamming.bits_to_byte(chunk)
            )

        return bytes(result)

    # =========================================================================
    # REPAIR ONLY
    # =========================================================================

    @staticmethod
    def repair_data(data: bytes):

        bits = []

        for byte in data:

            bits.extend(
                Hamming.byte_to_bits(byte)
            )

        repaired_bits = []

        for i in range(0, len(bits), 7):

            chunk = bits[i:i+7]

            if len(chunk) < 7:
                continue

            chunk = chunk.copy()

            p1, p2, d1, p3, d2, d3, d4 = chunk

            c1 = p1 ^ d1 ^ d2 ^ d4
            c2 = p2 ^ d1 ^ d3 ^ d4
            c3 = p3 ^ d2 ^ d3 ^ d4

            error_pos = (
                c1 * 1 +
                c2 * 2 +
                c3 * 4
            )

            # -----------------------------------------------------------------
            # FIX ERROR
            # -----------------------------------------------------------------

            if error_pos != 0:

                chunk[error_pos - 1] ^= 1

            repaired_bits.extend(chunk)

        # ---------------------------------------------------------------------
        # BITS -> BYTES
        # ---------------------------------------------------------------------

        result = bytearray()

        for i in range(0, len(repaired_bits), 8):

            chunk = repaired_bits[i:i+8]

            while len(chunk) < 8:

                chunk.append(0)

            result.append(
                Hamming.bits_to_byte(chunk)
            )

        return bytes(result)