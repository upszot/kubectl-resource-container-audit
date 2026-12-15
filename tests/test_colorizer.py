import unittest

from krca.colorizer import ResourceColorizer


class TestColorizer(unittest.TestCase):
    def test_danger_and_warning_take_precedence_over_green(self):
        c = ResourceColorizer
        # 950m / 1000m = 95% (> danger 75%) aunque esté entre req=500m y lim=1000m
        u, r, l = c.colorize_usage("950m", "950Mi", "500m", "500Mi", "1000m", "1000Mi", 60, 75, 300, 5)[:3]
        self.assertEqual(u, c.RED)

        # 650m / 1000m = 65% (> warning 60%)
        u, r, l = c.colorize_usage("650m", "650Mi", "500m", "500Mi", "1000m", "1000Mi", 60, 75, 300, 5)[:3]
        self.assertEqual(u, c.YELLOW)

    def test_normal_green_usage(self):
        c = ResourceColorizer
        # 550m está entre 500m y 1000m y por debajo de warning (60%)
        u, r, l = c.colorize_usage("550m", "550Mi", "500m", "500Mi", "1000m", "1000Mi", 60, 75, 300, 5)[:3]
        self.assertEqual((u, r, l), (c.GREEN, c.GREEN, c.WHITE))

    def test_over_limit_keeps_red_even_with_large_diff(self):
        c = ResourceColorizer
        # lim/req = 1000% > diff_pct (300%), pero usage > limit debe mantener lim_color en RED
        u, r, l = c.colorize_usage("1200m", "1200Mi", "100m", "100Mi", "1000m", "1000Mi", 60, 75, 300, 5)[:3]
        self.assertEqual((u, l), (c.RED, c.RED))

    def test_large_diff_colors_limit_purple_when_not_exceeded(self):
        c = ResourceColorizer
        u, r, l = c.colorize_usage("500m", "500Mi", "100m", "100Mi", "1000m", "1000Mi", 60, 75, 300, 5)[:3]
        self.assertEqual(l, c.PURPLE)

    def test_underuse_and_below_request(self):
        c = ResourceColorizer
        # 10m / 500m = 2% < 5% -> BLUE
        _, r, _ = c.colorize_usage("10m", "10Mi", "500m", "500Mi", "1000m", "1000Mi", 60, 75, 300, 5)[:3]
        self.assertEqual(r, c.BLUE)

        # 200m < 500m (>= 5%) -> PURPLE
        _, r, _ = c.colorize_usage("200m", "200Mi", "500m", "500Mi", "1000m", "1000Mi", 60, 75, 300, 5)[:3]
        self.assertEqual(r, c.PURPLE)

    def test_missing_requests_and_limits_yellow(self):
        c = ResourceColorizer
        _, r, l = c.colorize_usage("100m", "100Mi", "<none>", "<none>", "<none>", "<none>", 60, 75, 300, 5)[:3]
        self.assertEqual((r, l), (c.YELLOW, c.YELLOW))

    def test_colorize_historical_peaks(self):
        c = ResourceColorizer
        colors = c.colorize_historical(
            "100m", "800m", "1200m",
            "100Mi", "650Mi", "1100Mi",
            "500m", "500Mi",
            "1000m", "1000Mi",
            60, 75, 300, 5,
        )
        self.assertEqual(colors["CPU_P95"], c.RED)
        self.assertEqual(colors["CPU_MAX"], c.RED)
        self.assertEqual(colors["MEM_P95"], c.YELLOW)
        self.assertEqual(colors["MEM_MAX"], c.RED)

    def test_colorize_status_and_restarts(self):
        c = ResourceColorizer
        self.assertEqual(c.colorize_status("Running", 0), (c.GREEN, c.WHITE))
        self.assertEqual(c.colorize_status("Terminated: Completed", 2), (c.YELLOW, c.YELLOW))
        self.assertEqual(c.colorize_status("Waiting: CrashLoopBackOff", 10), (c.RED, c.RED))
        self.assertEqual(c.colorize_status("Pending", 0), (c.BLUE, c.WHITE))

    def test_strip_colors(self):
        c = ResourceColorizer
        self.assertEqual(c.strip_colors(c.bold(c.red("alerta"))), "alerta")


if __name__ == "__main__":
    unittest.main()
