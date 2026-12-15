"""The secondary weighting keeps all votes, including contradictory and late ones."""
import unittest

from audit_repeats import endpoints, weight


def ride(number, origin, stop="KE", reach=12, day="2026-12-15"):
    return dict(date=day, number=number, origin=origin, stop=stop, reach=reach)


class RepeatedEndpoints(unittest.TestCase):
    def test_origins_and_row_order_do_not_multiply_the_weight(self):
        a, b = ride(5, "HKI"), ride(6, "HKI")
        first = [a, b]
        other = [ride(6, "TKL"), ride(5, "TKL")]
        self.assertEqual(endpoints(first), endpoints(other))
        rows = [(first, True), (other, False), ([a, ride(7, "HKI")], False)]
        result = weight(rows)
        self.assertEqual(result["unique"], 2)
        self.assertEqual(result["mixed"], 1)
        self.assertEqual(result["per_pair_pct"], 33.33)
        self.assertEqual(result["per_endpoints_pct"], 25)

    def test_repeated_stops_and_service_dates_remain_separate(self):
        a, b = ride(5, "HKI"), ride(6, "HKI")
        key = endpoints([a, b])
        for changed in [ride(5, "HKI", reach=14), ride(5, "HKI", day="2026-12-16")]:
            self.assertNotEqual(key, endpoints([changed, b]))
        self.assertNotEqual(key, endpoints([ride(5, "HKI", "TKL"), ride(6, "HKI", "TKL")]))


if __name__ == "__main__":
    unittest.main()
