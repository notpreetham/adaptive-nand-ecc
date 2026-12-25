from pathlib import Path
from simulator.nand import NAND

ROOT_DIR = Path(__file__).resolve().parent.parent
sample_path = ROOT_DIR / "data" / "samples" / "sample.txt"

ssd = NAND(blocks=4, pages_per_block=4, page_size=128)
file_id = ssd.run_storage(sample_path)
print('File ID:', file_id)
print(ssd.memory_map())
print('Recovered:', ssd.read_file(file_id))
print(ssd.get_block_health())
ssd.inject_drift()
print('After Drift:', ssd.read_file(file_id))