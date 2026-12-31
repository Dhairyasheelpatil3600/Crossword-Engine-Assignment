import unittest
from engine.grid import build_grid, GridError


class GridTests(unittest.TestCase):
    def test_builds_eight_connected_entries(self):
        words = ["STONE", "ONES", "TEN", "NOTE", "TONE", "NEST", "SENT", "TOES"]
        grid = build_grid(words)
        self.assertEqual(len(grid.rows()), 9)
        self.assertTrue(all(len(row) == 9 for row in grid.rows()))
        self.assertEqual(len(grid.entries()), 8)
        self.assertEqual(sorted(e["answer"] for e in grid.entries()), sorted(words))

    def test_rejects_duplicate_answers(self):
        with self.assertRaisesRegex(GridError, "eight unique"):
            build_grid(["STONE", "STONE", "TEN", "NOTE", "TONE", "NEST", "SENT", "TOES"])

    def test_rejects_invalid_answer_characters(self):
        with self.assertRaisesRegex(GridError, "3 to 9 A-Z"):
            build_grid(["ST-NE", "ONES", "TEN", "NOTE", "TONE", "NEST", "SENT", "TOES"])


if __name__ == "__main__":
    unittest.main()
