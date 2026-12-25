class FileMapper:
    def __init__(self):
        self.map = {}
        self.counter = 1

    def add(self, locations, meta=None):
        file_id = self.counter
        self.counter += 1
        self.map[file_id] = {"locations": locations, "meta": meta or {}}
        return file_id

    def get(self, file_id):
        return self.map.get(file_id)