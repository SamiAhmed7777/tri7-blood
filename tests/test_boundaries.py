import unittest
from unittest.mock import patch

from compare_headers import BLOCK_ID, BOUNDARIES, GENESIS, compare, require_boundaries


class BoundaryTests(unittest.TestCase):
    def setUp(self):
        self.rows = {h: (f"{h:064x}", bytes(80)) for h in BOUNDARIES}
        self.rows[0] = (BLOCK_ID, GENESIS)
        self.tip = max(BOUNDARIES)

    def test_coverage(self):
        require_boundaries("main", self.rows, self.tip)
        for net, tip in [("test", self.tip), ("main", self.tip - 1), ("main", self.tip + 1)]:
            with self.assertRaises(ValueError):
                require_boundaries(net, self.rows, tip)

    def test_missing(self):
        for height in BOUNDARIES:
            rows = self.rows.copy()
            del rows[height]
            with self.assertRaisesRegex(ValueError, "coverage"):
                require_boundaries("main", rows, self.tip)

    def test_wrong_genesis(self):
        self.rows[0] = (BLOCK_ID, bytes(80))
        with self.assertRaisesRegex(ValueError, "genesis"):
            require_boundaries("main", self.rows, self.tip)

    def test_duplicate(self):
        self.rows[9000] = self.rows[9001]
        with self.assertRaisesRegex(ValueError, "duplicate"):
            require_boundaries("main", self.rows, self.tip)

    def test_hash_wrong_endian_or_extra_output(self):
        data = ("main", "a" * 40, {0: self.rows[0]})
        with patch("compare_headers.load", return_value=data):
            for bad in (bytes.fromhex(BLOCK_ID), bytes.fromhex(BLOCK_ID)[::-1] + b"\n", b""):
                with patch("compare_headers.subprocess.check_output", return_value=bad):
                    with self.assertRaisesRegex(ValueError, "Hash9"):
                        compare("a", "b", "inspector", "hash")
