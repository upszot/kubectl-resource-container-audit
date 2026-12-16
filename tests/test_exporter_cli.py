import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

import krca
from krca.__main__ import main as cli_main
from krca.cli import parse_args, show_help
from krca.colorizer import ResourceColorizer
from krca.core import KRCAnalyzer
from krca.exporter import Exporter
from krca.kubectl import KubectlClient


class TestExporterAndCLI(unittest.TestCase):
    def test_parse_args_does_not_mutate_argv(self):
        raw = ["-n", "dev", "-o", "custom-columns=POD,SAMPLES", "--no-color"]
        snapshot = list(raw)
        args = parse_args(raw)
        self.assertEqual(raw, snapshot)
        self.assertEqual(args.namespace, "dev")
        self.assertEqual(args.custom_columns, ["POD", "SAMPLES"])
        self.assertTrue(args.history)

    def test_main_does_not_mutate_sys_argv(self):
        orig = list(sys.argv)
        out = io.StringIO()
        with redirect_stdout(out):
            rc = cli_main(["--version"])
        self.assertEqual(rc, 0)
        self.assertIn(f"v{krca.__version__}", out.getvalue())
        self.assertEqual(sys.argv, orig)

    def test_cli_validations_reject_invalid_options(self):
        bad_cases = [
            ["-o", "json"],
            ["-o", "custom-columns=NOEXISTE"],
            ["--warning-pct", "90", "--danger-pct", "50"],
            ["--underuse-pct", "80", "--warning-pct", "60"],
            ["--diff-pct", "0"],
            ["--prometheus-timeout", "0"],
        ]
        for argv in bad_cases:
            with self.subTest(argv=argv):
                err = io.StringIO()
                with redirect_stderr(err), self.assertRaises(SystemExit) as ctx:
                    parse_args(argv)
                self.assertEqual(ctx.exception.code, 2)
                self.assertTrue(err.getvalue().strip())

    def test_show_help_icons_colors_and_no_color(self):
        out = io.StringIO()
        with redirect_stdout(out):
            show_help(use_color=True)
        colored_help = out.getvalue()
        self.assertIn("Umbrales configurables:", colored_help)
        self.assertNotIn("Umbles configurables:", colored_help)
        self.assertIn("Sistema de colores", colored_help)
        for icon in ("🟢", "🟡", "🔴", "🟣", "🔵"):
            self.assertIn(icon, colored_help)
        self.assertIn("\033[", colored_help)

        out_plain = io.StringIO()
        with redirect_stdout(out_plain):
            rc = cli_main(["--help", "--no-color"])
        self.assertEqual(rc, 0)
        self.assertNotIn("\033[", out_plain.getvalue())
        self.assertIn("🟢", out_plain.getvalue())

    def test_ansi_to_html_escaping_and_span_balance(self):
        html_none = Exporter._ansi_to_html(f"{ResourceColorizer.YELLOW}<none>{ResourceColorizer.RESET}")
        self.assertEqual(html_none, '<span style="color: #cccc00;">&lt;none&gt;</span>')

        html_xss = Exporter._ansi_to_html(
            f"{ResourceColorizer.BOLD}{ResourceColorizer.RED}<script>alert(1)</script>{ResourceColorizer.RESET}"
        )
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html_xss)
        self.assertNotIn("<script>", html_xss)
        self.assertEqual(html_xss.count("<span"), 2)
        self.assertEqual(html_xss.count("</span>"), 2)

        html_unclosed = Exporter._ansi_to_html("\033[32mRunning")
        self.assertEqual(html_unclosed, '<span style="color: #00cc00;">Running</span>')

    def test_html_export_structured_and_orientation_and_resize_js(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            portrait_path = os.path.join(tmpdir, "portrait.html")
            landscape_path = os.path.join(tmpdir, "landscape.html")

            Exporter.export(
                data="",
                output_file=portrait_path,
                use_color=True,
                force=True,
                landscape=False,
                headers=["NAMESPACE", "POD", "LIM_CPU"],
                rows=[[ResourceColorizer.colorize_namespace("dev"), "app-1", f"{ResourceColorizer.YELLOW}<none>{ResourceColorizer.RESET}"]],
                show_index=True,
            )
            with open(portrait_path, encoding="utf-8") as f:
                html_body = f.read()
            self.assertIn("<th>#</th>", html_body)
            self.assertIn("<td>0</td>", html_body)
            self.assertIn("&lt;none&gt;", html_body)
            self.assertIn("size: A4 portrait;", html_body)
            self.assertNotIn("size: A4 landscape;", html_body)
            self.assertEqual(html_body.count("<span"), html_body.count("</span>"))
            self.assertIn("querySelectorAll('tbody tr:first-child td')", html_body)

            Exporter.export(
                data="",
                output_file=landscape_path,
                use_color=True,
                force=True,
                landscape=True,
                headers=["POD"],
                rows=[["app-1"]],
                show_index=False,
            )
            with open(landscape_path, encoding="utf-8") as f:
                html_ls = f.read()
            self.assertIn("size: A4 landscape;", html_ls)
            self.assertNotIn("<th>#</th>", html_ls)

    def test_existing_file_without_force_returns_exit_1_on_stderr(self):
        pods_mock = {
            "items": [
                {
                    "metadata": {"name": "app-1", "namespace": "dev"},
                    "spec": {"containers": [{"name": "app", "resources": {}}]},
                    "status": {"phase": "Running", "containerStatuses": [{"name": "app", "restartCount": 0, "state": {"running": {}}}]},
                }
            ]
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = os.path.join(tmpdir, "exists.html")
            with open(out_path, "w", encoding="utf-8") as f:
                f.write("old")

            args = parse_args(["-n", "dev", "--no-color", "--output-file", out_path])
            out, err = io.StringIO(), io.StringIO()
            with patch.object(KubectlClient, "get_pods", return_value=pods_mock), \
                 patch.object(KubectlClient, "get_metrics", return_value={}), \
                 redirect_stdout(out), redirect_stderr(err):
                rc = KRCAnalyzer(args).analyze()

            self.assertEqual(rc, 1)
            self.assertEqual(out.getvalue(), "")
            self.assertEqual(err.getvalue().count("ya existe"), 1)
            self.assertNotIn("\033[", err.getvalue())

            args_force = parse_args(["-n", "dev", "--force", "--output-file", out_path])
            with patch.object(KubectlClient, "get_pods", return_value=pods_mock), \
                 patch.object(KubectlClient, "get_metrics", return_value={}):
                rc_force = KRCAnalyzer(args_force).analyze()
            self.assertEqual(rc_force, 0)

    def test_pdf_export_disables_resizable_columns(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            pdf_path = os.path.join(tmpdir, "report.pdf")
            captured = {}

            def fake_wkhtmltopdf(cmd, **kwargs):
                with open(cmd[-2], encoding="utf-8") as f:
                    captured["html"] = f.read()

            out = io.StringIO()
            with patch("subprocess.run", side_effect=fake_wkhtmltopdf), redirect_stdout(out):
                Exporter.export(
                    data="",
                    output_file=pdf_path,
                    use_color=False,
                    force=True,
                    landscape=True,
                    headers=["POD", "LIM_CPU"],
                    rows=[["app-1", "<none>"]],
                )

            self.assertNotIn('class="resizable"', captured["html"])
            self.assertNotIn("<script>", captured["html"])
            self.assertIn("&lt;none&gt;", captured["html"])
            self.assertIn("size: A4 landscape;", captured["html"])

    def test_colors_kept_in_pipes_and_respect_no_color(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("NO_COLOR", None)
            self.assertTrue(KRCAnalyzer(parse_args(["-n", "dev"])).use_color)
            self.assertFalse(KRCAnalyzer(parse_args(["-n", "dev", "--no-color"])).use_color)

        with patch.dict(os.environ, {"NO_COLOR": "1"}):
            self.assertFalse(KRCAnalyzer(parse_args(["-n", "dev"])).use_color)
            self.assertTrue(KRCAnalyzer(parse_args(["-n", "dev", "--output-file", "out.html"])).use_color)
            self.assertFalse(
                KRCAnalyzer(parse_args(["-n", "dev", "--no-color", "--output-file", "out.html"])).use_color
            )


if __name__ == "__main__":
    unittest.main()
