# ============================================
# TLC NAND STORAGE VISUALIZATION (Person A)
# Save as: tlc_visualizer.py
# Run: python tlc_visualizer.py
# ============================================

import math

# --------------------------------------------
# TLC CELL
# Each TLC Cell stores 3 bits (8 states)
# --------------------------------------------

class TLCCell:
    def __init__(self, bits="000"):
        self.bits = bits   # 3-bit string

    def set_bits(self, bits):
        self.bits = bits

    def get_bits(self):
        return self.bits

    def get_level(self):
        return int(self.bits, 2)


# --------------------------------------------
# PAGE
# --------------------------------------------

class Page:
    def __init__(self, cells_per_page=8):
        self.cells = [TLCCell() for _ in range(cells_per_page)]

    def write_bits(self, bitstream):
        chunks = [bitstream[i:i+3] for i in range(0, len(bitstream), 3)]

        for i in range(len(self.cells)):
            if i < len(chunks):
                chunk = chunks[i].ljust(3, "0")
                self.cells[i].set_bits(chunk)
            else:
                self.cells[i].set_bits("000")

    def read_bits(self):
        return "".join(cell.get_bits() for cell in self.cells)


# --------------------------------------------
# BLOCK
# --------------------------------------------

class Block:
    def __init__(self, block_id, pages_per_block=4, cells_per_page=8):
        self.block_id = block_id
        self.pages = [Page(cells_per_page) for _ in range(pages_per_block)]
        self.cycles = 0
        self.health = 1.0


# --------------------------------------------
# TLC NAND
# --------------------------------------------

class TLCNAND:
    def __init__(self, num_blocks=4):
        self.blocks = [Block(i) for i in range(num_blocks)]

    def text_to_bits(self, text):
        return "".join(format(ord(c), "08b") for c in text)

    def store_text(self, text):
        bits = self.text_to_bits(text)

        page_capacity = 8 * 3   # 8 cells × 3 bits = 24 bits per page

        ptr = 0

        for block in self.blocks:
            for page in block.pages:
                if ptr >= len(bits):
                    return

                chunk = bits[ptr:ptr+page_capacity]
                page.write_bits(chunk)

                ptr += page_capacity
                block.cycles += 1
                block.health = max(0, 1 - block.cycles / 100)

    # ----------------------------------------
    # VISUALIZATION
    # ----------------------------------------

    def show_storage(self):
        print("\n========== TLC NAND MEMORY MAP ==========\n")

        for block in self.blocks:

            print(f"BLOCK {block.block_id}")
            print(f"Cycles : {block.cycles}")
            print(f"Health : {block.health:.2f}")
            print("-" * 50)

            for p_index, page in enumerate(block.pages):

                print(f"Page {p_index}")

                row = ""
                for cell in page.cells:
                    row += f"[{cell.get_bits()}] "

                print(row)

                levels = ""
                for cell in page.cells:
                    levels += f"  {cell.get_level()}   "

                print("Lvl:", levels)
                print()

            print("=" * 50)


# --------------------------------------------
# MAIN
# --------------------------------------------

if __name__ == "__main__":

    nand = TLCNAND()

    text = input("Enter text to store: ")

    nand.store_text(text)

    nand.show_storage()