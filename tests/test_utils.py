import unittest

from krca.utils import (
    KRCAUtils,
    escape_promql_label,
    format_duration,
    nice_step,
    normalize_memory_usage,
    parse_cpu_to_millicores,
    parse_duration,
    parse_memory_to_mib,
)


class TestUtils(unittest.TestCase):
    def test_parse_duration_valid(self):
        self.assertEqual(parse_duration("30s"), 30.0)
        self.assertEqual(parse_duration("90m"), 5400.0)
        self.assertEqual(parse_duration("12h"), 43200.0)
        self.assertEqual(parse_duration("7d"), 604800.0)
        self.assertEqual(parse_duration("1d12h"), 129600.0)
        self.assertEqual(parse_duration("2w"), 1209600.0)
        self.assertEqual(parse_duration("120"), 120.0)
        self.assertEqual(parse_duration(60), 60.0)

    def test_parse_duration_invalid(self):
        for bad in ("", "0s", "-5m", "abc", "5x", True, 0, -10):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    parse_duration(bad)

    def test_format_duration(self):
        self.assertEqual(format_duration(0), "0s")
        self.assertEqual(format_duration(90), "1m30s")
        self.assertEqual(format_duration(129600), "1d12h")
        self.assertEqual(format_duration(604800), "1w")

    def test_nice_step(self):
        self.assertEqual(nice_step(3600), 30)
        self.assertEqual(nice_step(86400), 300)
        self.assertEqual(nice_step(604800), 3600)

    def test_parse_cpu_to_millicores(self):
        self.assertEqual(parse_cpu_to_millicores("500m"), 500.0)
        self.assertEqual(parse_cpu_to_millicores("1"), 1000.0)
        self.assertEqual(parse_cpu_to_millicores("0.5"), 500.0)
        self.assertAlmostEqual(parse_cpu_to_millicores("250000n"), 0.25)
        self.assertAlmostEqual(parse_cpu_to_millicores("500u"), 0.5)
        self.assertIsNone(parse_cpu_to_millicores("<none>"))
        self.assertIsNone(parse_cpu_to_millicores("-"))
        self.assertIsNone(parse_cpu_to_millicores(None))
        self.assertIsNone(parse_cpu_to_millicores("bad"))

    def test_parse_memory_to_mib(self):
        self.assertEqual(parse_memory_to_mib("128Mi"), 128.0)
        self.assertEqual(parse_memory_to_mib("1Gi"), 1024.0)
        self.assertEqual(parse_memory_to_mib("1024Ki"), 1.0)
        self.assertEqual(parse_memory_to_mib("1Ti"), 1024.0 * 1024)
        self.assertEqual(parse_memory_to_mib("1Ei"), 1024.0 ** 4)
        self.assertAlmostEqual(parse_memory_to_mib("1048576"), 1.0)
        self.assertGreater(parse_memory_to_mib("500M"), 476.0)
        self.assertGreater(parse_memory_to_mib("1000k"), 0.9)
        self.assertIsNone(parse_memory_to_mib("<none>"))
        self.assertIsNone(parse_memory_to_mib("-"))
        self.assertIsNone(parse_memory_to_mib("not-a-size"))

    def test_normalize_memory_usage(self):
        self.assertEqual(normalize_memory_usage("128Mi"), "128Mi")
        self.assertEqual(normalize_memory_usage("2Ti"), "2Ti")
        self.assertEqual(normalize_memory_usage("500M"), "500M")
        self.assertEqual(normalize_memory_usage("1024Ki"), "1024Ki")
        self.assertEqual(normalize_memory_usage("256"), "256Mi")
        self.assertEqual(normalize_memory_usage("1Ei"), "1Ei")
        self.assertEqual(normalize_memory_usage("-"), "-")
        self.assertEqual(normalize_memory_usage(None), "-")
        self.assertEqual(normalize_memory_usage("invalid"), "-")

    def test_escape_promql_label(self):
        self.assertEqual(escape_promql_label("prod"), "prod")
        self.assertEqual(escape_promql_label('a"b\\c\nd'), 'a\\"b\\\\c\\nd')

    def test_validate_thresholds(self):
        self.assertTrue(KRCAUtils.validate_thresholds(60, 75, 300, 5))
        self.assertFalse(KRCAUtils.validate_thresholds(90, 50, 300, 5))
        self.assertFalse(KRCAUtils.validate_thresholds(60, 75, 0, 5))
        self.assertFalse(KRCAUtils.validate_thresholds(60, 75, 300, 60))
        self.assertFalse(KRCAUtils.validate_thresholds(60, 75, 300, -1))


if __name__ == "__main__":
    unittest.main()
