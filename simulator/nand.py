from simulator.block import Block
from simulator.mapper import FileMapper
from simulator.health import calculate_health
import random


class NAND:
    def __init__(self, blocks=4, pages_per_block=4, page_size=128):
        self.page_size = page_size
        self.blocks = [Block(pages_per_block, page_size, i) for i in range(blocks)]
        self.mapper = FileMapper()

    def text_to_bits(self, text):
        return ''.join(format(ord(c), '08b') for c in text)

    def bits_to_text(self, bits):
        chars = []

        for i in range(0, len(bits), 8):
            byte = bits[i:i+8]

            if len(byte) == 8:
                chars.append(chr(int(byte, 2)))

        return ''.join(chars).rstrip('\x00')

    def _free_page(self):
        for block in self.blocks:
            for p_idx, page in enumerate(block.pages):
                if not page.used:
                    return block, p_idx

        return None, None

    def run_storage(self, file_path):
        with open(file_path, "r", encoding="utf-8") as f:
            data = f.read()

        bits = self.text_to_bits(data)

        chunks = [
            bits[i:i+self.page_size]
            for i in range(0, len(bits), self.page_size)
        ]

        locations = []

        for chunk in chunks:
            block, p_idx = self._free_page()

            if block is None:
                raise Exception("Storage Full")

            block.pages[p_idx].write_bits(chunk)
            block.cycles += 1
            block.health = calculate_health(block.cycles)

            locations.append((block.block_id, p_idx, len(chunk)))

        return self.mapper.add(locations, {"name": file_path})

    def read_file(self, file_id):
        info = self.mapper.get(file_id)

        if not info:
            return None

        bits = ""

        for b_id, p_id, valid_len in info["locations"]:
            page_bits = self.blocks[b_id].pages[p_id].read_bits()
            bits += page_bits[:valid_len]

        return self.bits_to_text(bits)

    def get_block_health(self):
        result = []

        for b in self.blocks:
            result.append({
                "block_id": b.block_id,
                "cycles": b.cycles,
                "health": round(b.health, 3)
            })

        return result

    def inject_drift(self, probability=0.02):
        for block in self.blocks:
            for page in block.pages:
                if page.used:
                    for cell in page.cells:
                        if random.random() < probability:
                            cell.value = 1 - cell.value
                            cell.drifted = True

    def memory_map(self):
        lines = []

        for block in self.blocks:
            lines.append(
                f"Block {block.block_id} | cycles={block.cycles} | health={block.health:.2f}"
            )

            for i, page in enumerate(block.pages):
                status = "USED" if page.used else "EMPTY"
                lines.append(f"   Page {i}: {status}")

        return "\n".join(lines)