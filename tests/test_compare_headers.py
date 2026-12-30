import json
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import subprocess
from compare_headers import compare, expected_report


class CompareTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.header = struct.pack("<I32s32sIII", 1, bytes(32), bytes(range(32)), 1405500418, 0x1e0fffff, 43)
        self.record = {"height": 0, "hash": "ab"*32, "header": self.header.hex()}
        self.c = self.write("classic")
        self.t = self.write("tri7")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, implementation, **changes):
        p = self.root / (implementation + ".json")
        obj = dict(implementation=implementation, network="main", source_commit="a"*40, records=[self.record])
        obj.update(changes)
        p.write_text(json.dumps(obj))
        return p

    def run_compare(self):
        with patch("compare_headers.subprocess.run", return_value=subprocess.CompletedProcess([], 0, expected_report(self.header))) as runner:
            out = compare(self.c, self.t, "/unused/mock")
            runner.assert_called_once()
            return out

    def test_matching_synthetic_header(self):
        self.assertEqual(self.run_compare()["headers_compared"], 1)

    def test_different_network(self):
        self.write("tri7", network="test")
        with self.assertRaisesRegex(ValueError, "network"):
            self.run_compare()

    def test_partial_coverage(self):
        self.write("tri7", records=[dict(self.record, height=1)])
        with self.assertRaisesRegex(ValueError, "coverage"):
            self.run_compare()

    def test_empty(self):
        self.write("tri7", records=[])
        with self.assertRaisesRegex(ValueError, "empty"):
            self.run_compare()

    def test_duplicate(self):
        self.write("tri7", records=[self.record, self.record])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.run_compare()

    def test_hash_disagreement(self):
        self.write("tri7", records=[dict(self.record, hash="cd"*32)])
        with self.assertRaisesRegex(ValueError, "disagreement"):
            self.run_compare()

    def test_header_disagreement(self):
        self.write("tri7", records=[dict(self.record, header=(self.header[:-1]+b"\xff").hex())])
        with self.assertRaisesRegex(ValueError, "disagreement"):
            self.run_compare()

    def test_invalid_header(self):
        self.write("tri7", records=[dict(self.record, header="00")])
        with self.assertRaisesRegex(ValueError, "invalid header"):
            self.run_compare()

    def test_native_disagreement(self):
        with patch("compare_headers.subprocess.run", return_value=subprocess.CompletedProcess([], 0, b"wrong")):
            with self.assertRaisesRegex(ValueError, "Blood"):
                compare(self.c, self.t, "/unused/mock")

    def test_expected_unsigned_max(self):
        header = struct.pack("<I32s32sIII", 0xffffffff, bytes(32), bytes(32), 0xffffffff, 0xffffffff, 0xffffffff)
        self.assertTrue(expected_report(header).startswith(b"4294967295 4294967295 4294967295 4294967295 "))


if __name__ == "__main__":
    unittest.main()
