from simulator.page import Page

class Block:
    def __init__(self, pages_per_block=8, page_size=128, block_id=0):
        self.block_id = block_id
        self.pages = [Page(page_size) for _ in range(pages_per_block)]
        self.cycles = 0
        self.health = 1.0

    def update_health(self, max_cycles=1000):
        self.health = max(0.0, 1 - self.cycles/max_cycles)