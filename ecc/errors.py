# errors/errors.py

import random

class ErrorInjector:
    """Simulate NAND flash errors."""

    @staticmethod
    def random_bit_flips(data: bytes, bit_error_rate: float = 0.01) -> bytes:
        """Flip each bit independently."""
        data_arr = bytearray(data)
        for i in range(len(data_arr)):
            mask = 0
            for bit in range(8):
                if random.random() < bit_error_rate:
                    mask |= (1 << bit)
            data_arr[i] ^= mask
        return bytes(data_arr)

    @staticmethod
    def burst_error(data: bytes, burst_length: int = 8, burst_prob: float = 0.05) -> bytes:
        """Flip a whole block of consecutive bytes."""
        if random.random() > burst_prob:
            return data
        data_arr = bytearray(data)
        start = random.randint(0, len(data_arr) - 1)
        for i in range(burst_length):
            idx = (start + i) % len(data_arr)
            data_arr[idx] ^= 0xFF   # flip all bits
        return bytes(data_arr)

    @staticmethod
    def retention_corruption(data: bytes, age_days: int = 365, severity: float = 0.1) -> bytes:
        """Charge loss over time – older data more errors."""
        data_arr = bytearray(data)
        flip_prob = min(0.5, (age_days / 1000) * severity)
        for i in range(len(data_arr)):
            if random.random() < flip_prob:
                bit = random.randint(0, 7)
                data_arr[i] ^= (1 << bit)
        return bytes(data_arr)

    @staticmethod
    def neighbor_interference(data: bytes, strength: float = 0.05) -> bytes:
        """Read disturb / cell interference."""
        data_arr = bytearray(data)
        for i in range(len(data_arr)):
            if random.random() < strength:
                data_arr[i] ^= 0b00110011
        return bytes(data_arr)