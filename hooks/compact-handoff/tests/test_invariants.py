"""Runs the invariant checks in invariants.py, one unittest subtest per check."""
import unittest

import invariants


class Invariants(unittest.TestCase):
    def test_every_invariant_check_passes(self):
        self.assertGreater(len(invariants.results), 60)
        for name, ok, detail in invariants.results:
            with self.subTest(name):
                self.assertTrue(ok, detail)


if __name__ == "__main__":
    unittest.main()
