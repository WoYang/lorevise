import unittest

from route import distance


class RouteTest(unittest.TestCase):
    def test_round_after_sum(self):
        self.assertEqual(distance([450, 450]), "1 km")
        self.assertEqual(distance([500]), "1 km")
        self.assertEqual(distance([499]), "0 km")

    def test_missing(self):
        self.assertEqual(distance(None), "Unknown")
        self.assertEqual(distance([]), "0 km")


if __name__ == "__main__":
    unittest.main()
