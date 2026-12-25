from simulator.cell import Cell
class Page:
    def __init__(self, size=128):
        self.size = size
        self.cells = [Cell() for _ in range(size)]
        self.used = False

    def write_bits(self, bits):
        bits = bits[:self.size]
        for i,b in enumerate(bits):
            self.cells[i].write(int(b))
        for i in range(len(bits), self.size):
            self.cells[i].write(0)
        self.used = True

    def read_bits(self):
        return ''.join(str(c.read()) for c in self.cells)