# bio_repair/crc.py

import zlib


class CRC:
    """
    CRC utility class
    Supports:
        - CRC-8
        - CRC-32
    """

    # ==========================================================
    # CRC-8
    # Polynomial = 0x07
    # ==========================================================

    @staticmethod
    def crc8(data: bytes) -> int:

        crc = 0x00

        poly = 0x07

        for byte in data:

            crc ^= byte

            for _ in range(8):

                if crc & 0x80:

                    crc = (
                        (crc << 1) ^ poly
                    ) & 0xFF

                else:

                    crc = (
                        crc << 1
                    ) & 0xFF

        return crc

    # ==========================================================
    # CRC-32
    # ==========================================================

    @staticmethod
    def crc32(data: bytes) -> int:

        return zlib.crc32(data)

    # ==========================================================
    # GENERATE
    # ==========================================================

    @staticmethod
    def generate(
        data: bytes,
        method="crc8"
    ):

        if method == "crc8":

            return CRC.crc8(data)

        elif method == "crc32":

            return CRC.crc32(data)

        else:

            raise ValueError(
                f"Unsupported CRC method: {method}"
            )

    # ==========================================================
    # COMPATIBILITY FUNCTION
    # ==========================================================

    @staticmethod
    def compute(
        data: bytes,
        method="crc8"
    ):

        # Alias for old code compatibility

        return CRC.generate(
            data,
            method
        )

    # ==========================================================
    # VERIFY
    # ==========================================================

    @staticmethod
    def verify(
        data: bytes,
        expected_crc: int,
        method="crc8"
    ):

        actual_crc = CRC.generate(
            data,
            method
        )

        return actual_crc == expected_crc