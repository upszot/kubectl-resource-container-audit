import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import MagicMock, patch

from krca.cli import parse_args
from krca.core import KRCAnalyzer
from krca.history import HistoryAnalyzer
from krca.kubectl import KubectlClient
from krca.prometheus import PrometheusClient


def _make_pod(ns, name, container, req_cpu, lim_cpu, req_mem, lim_mem, node="worker-1", restarts=0):
    return {
        "metadata": {"name": name, "namespace": ns},
        "spec": {
            "nodeName": node,
            "containers": [
                {
                    "name": container,
                    "resources": {
                        "requests": (
                            ({"cpu": req_cpu} if req_cpu else {})
                            | ({"memory": req_mem} if req_mem else {})
                        ),
                        "limits": (
                            ({"cpu": lim_cpu} if lim_cpu else {})
                            | ({"memory": lim_mem} if lim_mem else {})
                        ),
                    },
                }
            ],
        },
        "status": {
            "hostIP": "10.0.0.1",
            "phase": "Running",
            "containerStatuses": [
                {"name": container, "restartCount": restarts, "state": {"running": {}}}
            ],
        },
    }


class TestFiltersSortAndClusterFlags(unittest.TestCase):
    def test_selector_node_field_selector_context_and_kubeconfig_commands(self):
        calls = []

        def fake_run(cmd, **kwargs):
            calls.append(cmd)
            res = MagicMock()
            if "top" in cmd:
                res.stdout = "elastic-agent-1 elastic-agent 100m 256Mi\n"
            elif "get" in cmd:
                res.stdout = json.dumps({"items": []})
            else:
                res.stdout = "kube-system\n"
            return res

        args = parse_args([
            "-n", "kube-system",
            "-l", "app.kubernetes.io/name=elastic-agent",
            "--node", "worker-01",
            "--field-selector", "status.phase=Running",
            "--context", "prod-ctx",
            "--kubeconfig", "/tmp/kc.yaml",
            "--no-color",
        ])

        out = io.StringIO()
        with patch("subprocess.run", side_effect=fake_run), redirect_stdout(out):
            rc = KRCAnalyzer(args).analyze()
        self.assertEqual(rc, 0)

        get_cmd = next(c for c in calls if "get" in c)
        top_cmd = next(c for c in calls if "top" in c)

        # --kubeconfig y --context en ambos comandos
        for cmd in (get_cmd, top_cmd):
            self.assertEqual(cmd[:5], ["kubectl", "--kubeconfig", "/tmp/kc.yaml", "--context", "prod-ctx"])
            self.assertIn("-l", cmd)
            self.assertEqual(cmd[cmd.index("-l") + 1], "app.kubernetes.io/name=elastic-agent")

        # --field-selector combinado con --node SÓLO en get pods (nunca en top pods)
        self.assertIn("--field-selector", get_cmd)
        self.assertEqual(
            get_cmd[get_cmd.index("--field-selector") + 1],
            "spec.nodeName=worker-01,status.phase=Running",
        )
        self.assertNotIn("--field-selector", top_cmd)

    def test_prometheus_client_propagates_context_and_kubeconfig(self):
        seen = []

        def fake_run(cmd, **kwargs):
            seen.append(cmd)
            res = MagicMock()
            res.stdout = '{"items": []}'
            return res

        args = parse_args([
            "--history",
            "--context", "prod-ctx",
            "--kubeconfig", "/tmp/kc.yaml",
        ])
        ha = HistoryAnalyzer(args, namespace="dev")
        self.assertEqual(ha.client.context, "prod-ctx")
        self.assertEqual(ha.client.kubeconfig, "/tmp/kc.yaml")

        with patch("subprocess.run", side_effect=fake_run):
            ha.client._list_services()
        self.assertEqual(seen[0][1:5], ["--kubeconfig", "/tmp/kc.yaml", "--context", "prod-ctx"])

    def test_sort_by_numeric_cpu_and_memory_with_missing_always_last(self):
        pods = {
            "items": [
                _make_pod("ns", "pod-small", "app", "50m", "100m", "64Mi", "128Mi", restarts=1),
                _make_pod("ns", "pod-none", "app", None, None, None, None, restarts=0),
                _make_pod("ns", "pod-cores", "app", "1", "2", "1Gi", "2Gi", restarts=9),
                _make_pod("ns", "pod-mid", "app", "500m", "1", "512Mi", "1Gi", restarts=3),
            ]
        }
        metrics = {
            ("ns", "pod-small"): {"app": {"cpu": "50m", "memory": "500Ki"}},
            ("ns", "pod-cores"): {"app": {"cpu": "2", "memory": "2Gi"}},
            ("ns", "pod-mid"): {"app": {"cpu": "998m", "memory": "900Mi"}},
            # pod-none sin métricas -> "-"
        }

        # Descendente por CPU: 2 (2000m) > 998m > 50m > "-"
        args_desc = parse_args(["-n", "ns", "--sort-by=cpu", "--no-color", "--no-headers"])
        out = io.StringIO()
        with patch.object(KubectlClient, "get_pods", return_value=pods), \
             patch.object(KubectlClient, "get_metrics", return_value=metrics), \
             redirect_stdout(out):
            self.assertEqual(KRCAnalyzer(args_desc).analyze(), 0)
        pod_order = [line.split()[1] for line in out.getvalue().strip().splitlines()]
        self.assertEqual(pod_order, ["pod-cores", "pod-mid", "pod-small", "pod-none"])

        # Ascendente por memoria (usando alias 'mem'): 500Ki < 900Mi < 2Gi, y "-" sigue último
        args_asc = parse_args(["-n", "ns", "--sort-by=mem", "--asc", "--no-color", "--no-headers"])
        out = io.StringIO()
        with patch.object(KubectlClient, "get_pods", return_value=pods), \
             patch.object(KubectlClient, "get_metrics", return_value=metrics), \
             redirect_stdout(out):
            self.assertEqual(KRCAnalyzer(args_asc).analyze(), 0)
        pod_order_asc = [line.split()[1] for line in out.getvalue().strip().splitlines()]
        self.assertEqual(pod_order_asc, ["pod-small", "pod-mid", "pod-cores", "pod-none"])

        # Ordenar por restarts sin -o wide sigue funcionando
        args_restarts = parse_args(["-n", "ns", "--sort-by=restarts", "--no-color", "--no-headers"])
        out = io.StringIO()
        with patch.object(KubectlClient, "get_pods", return_value=pods), \
             patch.object(KubectlClient, "get_metrics", return_value=metrics), \
             redirect_stdout(out):
            self.assertEqual(KRCAnalyzer(args_restarts).analyze(), 0)
        pod_order_r = [line.split()[1] for line in out.getvalue().strip().splitlines()]
        self.assertEqual(pod_order_r, ["pod-cores", "pod-mid", "pod-small", "pod-none"])

    def test_sort_by_historical_column_enables_history(self):
        args = parse_args(["-n", "ns", "-o", "custom-columns=POD,CPU", "--sort-by=mem-p95", "--no-color"])
        self.assertTrue(args.history)
        self.assertEqual(args.sort_by, "MEM_P95")
        analyzer = KRCAnalyzer(args)
        self.assertTrue(analyzer.include_history)

        pods = {
            "items": [
                _make_pod("ns", "pod-low", "app", "100m", "200m", "100Mi", "200Mi"),
                _make_pod("ns", "pod-high", "app", "100m", "200m", "100Mi", "200Mi"),
            ]
        }
        hist = {
            ("ns", "pod-low", "app"): {"mem": {"avg": 50.0, "p95": 80.0, "max": 90.0, "samples": 10}},
            ("ns", "pod-high", "app"): {"mem": {"avg": 200.0, "p95": 450.0, "max": 500.0, "samples": 10}},
        }
        out = io.StringIO()
        with patch.object(KubectlClient, "get_pods", return_value=pods), \
             patch.object(KubectlClient, "get_metrics", return_value={}), \
             patch.object(HistoryAnalyzer, "collect", return_value=hist), \
             redirect_stdout(out):
            self.assertEqual(analyzer.analyze(), 0)
        lines = out.getvalue().strip().splitlines()
        self.assertEqual(lines[1].split()[0], "pod-high")
        self.assertEqual(lines[2].split()[0], "pod-low")

    def test_top_sum_number_and_no_headers_terminal_and_html(self):
        pods = {
            "items": [
                _make_pod("ns", "p1", "app", "100m", "200m", "100Mi", "200Mi", restarts=2),
                _make_pod("ns", "p2", "app", "300m", "600m", "200Mi", "400Mi", restarts=5),
                _make_pod("ns", "p3", "app", "50m", "100m", "50Mi", "100Mi", restarts=1),
            ]
        }
        metrics = {
            ("ns", "p1"): {"app": {"cpu": "250m", "memory": "150Mi"}},
            ("ns", "p2"): {"app": {"cpu": "750m", "memory": "350Mi"}},
            ("ns", "p3"): {"app": {"cpu": "10m", "memory": "20Mi"}},
        }

        # --sort-by=cpu --top 2 --sum --number
        args = parse_args(["-n", "ns", "--sort-by=cpu", "--top", "2", "--sum", "--number", "--no-color"])
        out = io.StringIO()
        with patch.object(KubectlClient, "get_pods", return_value=pods), \
             patch.object(KubectlClient, "get_metrics", return_value=metrics), \
             redirect_stdout(out):
            self.assertEqual(KRCAnalyzer(args).analyze(), 0)

        lines = out.getvalue().strip().splitlines()
        # 1 header + 2 filas top + 1 fila TOTAL = 4 líneas
        self.assertEqual(len(lines), 4, out.getvalue())
        self.assertIn("p2", lines[1])
        self.assertIn("p1", lines[2])
        self.assertIn("TOTAL (2)", lines[3])
        self.assertIn("1000m", lines[3])  # 750m + 250m
        self.assertIn("400m", lines[3])   # req 300m + 100m
        self.assertIn("500Mi", lines[3])  # 350Mi + 150Mi

        # HTML con --sum --number --no-headers
        with tempfile.TemporaryDirectory() as tmpdir:
            html_path = os.path.join(tmpdir, "top2.html")
            args_html = parse_args([
                "-n", "ns", "--sort-by=cpu", "--top", "2", "--sum",
                "--number", "--no-headers", "--force", "--output-file", html_path,
            ])
            with patch.object(KubectlClient, "get_pods", return_value=pods), \
                 patch.object(KubectlClient, "get_metrics", return_value=metrics):
                self.assertEqual(KRCAnalyzer(args_html).analyze(), 0)

            with open(html_path, encoding="utf-8") as f:
                body = f.read()
            self.assertNotIn("<thead>", body)
            self.assertIn("TOTAL (2)", body)
            self.assertIn("1000m", body)
            # La fila TOTAL no recibe índice '2'
            self.assertIn("<tr><td></td><td>", body)

    def test_invalid_sort_by_and_top_fail_fast(self):
        for bad_argv in (["--sort-by=invalida"], ["--top", "0"], ["--top", "-3"]):
            with self.subTest(argv=bad_argv):
                err = io.StringIO()
                with redirect_stderr(err), self.assertRaises(SystemExit) as ctx:
                    parse_args(bad_argv)
                self.assertEqual(ctx.exception.code, 2)
                self.assertTrue(err.getvalue().strip())


if __name__ == "__main__":
    unittest.main()
