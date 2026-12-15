import json
import subprocess
import unittest
from unittest.mock import MagicMock, patch

from krca.cli import parse_args
from krca.core import KRCAnalyzer
from krca.kubectl import KubectlClient, KubectlError


class TestKubectlClient(unittest.TestCase):
    def test_execute_uses_shell_false_and_timeout(self):
        calls = []

        def fake_run(cmd, **kwargs):
            self.assertFalse(kwargs.get("shell"))
            self.assertIsInstance(cmd, list)
            self.assertEqual(kwargs.get("timeout"), KubectlClient.DEFAULT_TIMEOUT)
            calls.append(cmd)
            res = MagicMock()
            res.stdout = "{}"
            return res

        with patch("subprocess.run", side_effect=fake_run):
            KubectlClient.get_pods(namespace="foo; rm -rf /", all_namespaces=False)

        self.assertEqual(calls[0], ["kubectl", "get", "pods", "-n", "foo; rm -rf /", "-o", "json"])

    def test_execute_errors(self):
        with patch("subprocess.run", side_effect=FileNotFoundError()):
            with self.assertRaises(KubectlError) as ctx:
                KubectlClient.execute(["kubectl", "version"])
            self.assertIn("kubectl", str(ctx.exception))

        with patch("subprocess.run", side_effect=subprocess.TimeoutExpired(["kubectl"], 5)):
            with self.assertRaises(KubectlError) as ctx:
                KubectlClient.execute(["kubectl", "version"], timeout=5)
            self.assertIn("5s", str(ctx.exception))

        # ignore_errors=True devuelve string vacío
        with patch("subprocess.run", side_effect=FileNotFoundError()):
            self.assertEqual(KubectlClient.execute(["kubectl", "version"], ignore_errors=True), "")

    def test_get_metrics_resolves_current_namespace_once(self):
        calls = []

        def fake_run(cmd, **kwargs):
            calls.append(cmd)
            res = MagicMock()
            if cmd[:3] == ["kubectl", "config", "view"]:
                res.stdout = "mi-ns\n"
            elif cmd[:3] == ["kubectl", "top", "pods"]:
                res.stdout = "\n".join(f"pod-{i} app {i}m {i + 10}Mi" for i in range(40))
            return res

        with patch("subprocess.run", side_effect=fake_run):
            metrics = KubectlClient.get_metrics(namespace=None, all_namespaces=False)

        config_calls = [c for c in calls if c[:3] == ["kubectl", "config", "view"]]
        self.assertEqual(len(config_calls), 1)
        self.assertEqual(len(metrics), 40)
        self.assertEqual(metrics[("mi-ns", "pod-0")]["app"]["memory"], "10Mi")

    def test_multi_namespace_isolation_and_per_container_status(self):
        pods_payload = {
            "items": [
                {
                    "metadata": {"name": "redis-0", "namespace": "dev"},
                    "spec": {
                        "nodeName": "node-1",
                        "containers": [
                            {"name": "redis", "resources": {"requests": {"cpu": "100m", "memory": "128Mi"}}},
                            {"name": "exporter", "resources": {"requests": {"cpu": "50m", "memory": "64Mi"}}},
                        ],
                    },
                    "status": {
                        "hostIP": "10.0.0.1",
                        "phase": "Running",
                        "containerStatuses": [
                            {"name": "redis", "restartCount": 0, "state": {"running": {}}},
                            {"name": "exporter", "restartCount": 14, "state": {"waiting": {"reason": "CrashLoopBackOff"}}},
                        ],
                    },
                },
                {
                    "metadata": {"name": "redis-0", "namespace": "prod"},
                    "spec": {
                        "nodeName": "node-2",
                        "containers": [
                            {"name": "redis", "resources": {"requests": {"cpu": "500m", "memory": "1Gi"}}},
                        ],
                    },
                    "status": {"phase": "Pending"},
                },
            ]
        }
        top_all = (
            "dev redis-0 redis 20m 100Mi\n"
            "dev redis-0 exporter 5m 20Mi\n"
            "prod redis-0 redis 900m 2Ti\n"
        )

        def fake_run(cmd, **kwargs):
            res = MagicMock()
            if cmd[:3] == ["kubectl", "top", "pods"]:
                res.stdout = top_all
            elif cmd[:3] == ["kubectl", "get", "pods"]:
                res.stdout = json.dumps(pods_payload)
            return res

        with patch("subprocess.run", side_effect=fake_run):
            metrics = KubectlClient.get_metrics(all_namespaces=True)

        self.assertEqual(metrics[("dev", "redis-0")]["redis"]["cpu"], "20m")
        self.assertEqual(metrics[("prod", "redis-0")]["redis"]["cpu"], "900m")
        self.assertEqual(metrics[("prod", "redis-0")]["redis"]["memory"], "2Ti")

        args = parse_args(["-A", "-o", "wide", "--no-color"])
        analyzer = KRCAnalyzer(args)
        dev_rows = analyzer._process_pod_data(pods_payload["items"][0], metrics, {})
        prod_rows = analyzer._process_pod_data(pods_payload["items"][1], metrics, {})

        self.assertEqual((dev_rows[0][2], dev_rows[0][9], dev_rows[0][10]), ("redis", "Running", 0))
        self.assertEqual((dev_rows[1][2], dev_rows[1][9], dev_rows[1][10]), ("exporter", "Waiting: CrashLoopBackOff", 14))
        self.assertEqual((prod_rows[0][3], prod_rows[0][6], prod_rows[0][9], prod_rows[0][10]), ("900m", "2Ti", "Pending", 0))


if __name__ == "__main__":
    unittest.main()
