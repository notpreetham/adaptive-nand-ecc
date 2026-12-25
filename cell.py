class Cell:
    def __init__(self, value=0):
        self.value = value
        self.drifted = False

    def write(self, value:int):
        self.value = int(value)
        self.drifted = False

    def read(self):
        return self.value