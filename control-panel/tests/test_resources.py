import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import resources


class ResourcesTest(unittest.TestCase):
    def test_cpu_counts_guest_once_and_handles_new_core(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "stat"
            path.write_text("cpu  120 1 0 60 29 0 0 0 25 0\ncpu0 50 0 0 41 9 0 0 0 5 0\nintr 1\n")
            reading = resources.cpu_counters(path)
        self.assertEqual(reading, {"cpu": (210, 89), "cpu0": (100, 50)})
        self.assertEqual(resources.cpu_usage({"cpu": (110, 39)}, reading), {"cpu": 50.0, "cpu0": None})
        self.assertEqual(resources.cpu_usage(reading, reading), {"cpu": None, "cpu0": None})

    def test_memory_in_bytes_and_mmc_filters_partitions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            meminfo = root / "meminfo"
            meminfo.write_text("MemTotal: 1024 kB\nMemAvailable: 256 kB\nSwapTotal: 128 kB\nSwapFree: 32 kB\n")
            self.assertEqual(resources.memory_info(meminfo), {
                "ram": {"used": 768 * 1024, "total": 1024 * 1024},
                "swap": {"used": 96 * 1024, "total": 128 * 1024},
            })
            for name, kind in (("mmcblk0", "MMC"), ("mmcblk0p1", "MMC"), ("mmcblk1", "SD")):
                device = root / name
                (device / "device").mkdir(parents=True)
                (device / "device/type").write_text(kind)
                (device / "size").write_text("4096")
            self.assertEqual(resources.emmc_info(root), [{"name": "mmcblk0", "bytes": 4096 * 512}])
