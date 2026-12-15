import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from krca.cli import parse_args
from krca.colorizer import ResourceColorizer
from krca.core import KRCAnalyzer
from krca.history import HistoryAnalyzer
from krca.kubectl import KubectlClient
from krca.prometheus import PrometheusClient, PrometheusError


class TestPrometheusAndHistory(unittest.TestCase):
    def test_resolve_lists_services_once_when_none_found(self):
        client = PrometheusClient()
        calls = []
        client._list_services = lambda: calls.append(1) or []
        with self.assertRaises(PrometheusError):
            client.resolve()
        self.assertEqual(len(calls), 1)

    def test_resolve_prefers_https_on_9091_and_supports_http_fallback(self):
        services = [
            {
                "metadata": {"name": "thanos-querier", "namespace": "openshift-monitoring"},
                "spec": {"ports": [{"name": "web", "port": 9091}]},
            }
        ]

        # OpenShift HTTPS en 9091
        client_https = PrometheusClient()
        tried_https = []
        client_https._list_services = lambda: services

        def fake_https(raw_path, timeout=None):
            tried_https.append(raw_path)
            if "/https:thanos-querier:9091/" in raw_path:
                return {"status": "success", "data": {"result": []}}
            raise PrometheusError("http failed")

        client_https._get_json = fake_https
        self.assertEqual(client_https.resolve(), ("openshift-monitoring", "thanos-querier", 9091, "https"))
        self.assertEqual(client_https.endpoint, "https://openshift-monitoring/thanos-querier:9091")
        self.assertEqual(len(tried_https), 1)

        # Fallback automático a HTTP cuando 9091 no usa TLS
        client_http = PrometheusClient()
        tried_http = []
        client_http._list_services = lambda: services

        def fake_http(raw_path, timeout=None):
            tried_http.append(raw_path)
            if "/http:thanos-querier:9091/" in raw_path:
                return {"status": "success", "data": {"result": []}}
            raise PrometheusError("tls failed")

        client_http._get_json = fake_http
        self.assertEqual(client_http.resolve(), ("openshift-monitoring", "thanos-querier", 9091, "http"))
        self.assertEqual(len(tried_http), 2)

        # Error RBAC: no reintenta cambiando de esquema
        client_rbac = PrometheusClient()
        tried_rbac = []
        client_rbac._list_services = lambda: services

        def fake_rbac(raw_path, timeout=None):
            tried_rbac.append(raw_path)
            raise PrometheusError("Sin permisos para consultar Prometheus")

        client_rbac._get_json = fake_rbac
        with self.assertRaises(PrometheusError):
            client_rbac.resolve()
        self.assertEqual(len(tried_rbac), 1)

    def test_history_selector_and_defaults(self):
        args = parse_args(["--history"])
        ha = HistoryAnalyzer(args, namespace='prod-"1"')
        self.assertEqual(ha.window, 7 * 86400)
        self.assertEqual(ha.step, 300)
        self.assertIn('namespace="prod-\\"1\\""', ha._selector())

        args_all = parse_args(["-A", "--history"])
        ha_all = HistoryAnalyzer(args_all, namespace="ignored")
        self.assertNotIn("namespace=", ha_all._selector())

    def test_history_parallel_collect_and_samples_custom_columns(self):
        pod = {
            "metadata": {"name": "api-0", "namespace": "dev"},
            "spec": {"containers": [{"name": "api", "resources": {"requests": {"cpu": "100m", "memory": "128Mi"}, "limits": {"cpu": "500m", "memory": "512Mi"}}}]},
            "status": {"phase": "Running", "containerStatuses": [{"name": "api", "restartCount": 0, "state": {"running": {}}}]},
        }
        args = parse_args(["--history"])
        ha = HistoryAnalyzer(args, namespace="dev")
        ha.client._target = ("monitoring", "prometheus", 9090, "http")

        def fake_query_range(expr, start, end, step):
            self.assertIn('namespace="dev"', expr)
            if "cpu" in expr:
                return [{"metric": {"namespace": "dev", "pod": "api-0", "container": "api"}, "values": [[1, "0.1"], [2, "0.3"]]}]
            return [{"metric": {"namespace": "dev", "pod": "api-0", "container": "api"}, "values": [[1, str(100 * 1024 * 1024)], [2, str(300 * 1024 * 1024)]]}]

        ha.client.query_range = fake_query_range
        stats = ha.collect([pod])
        self.assertAlmostEqual(stats[("dev", "api-0", "api")]["cpu"]["avg"], 200.0)
        self.assertAlmostEqual(stats[("dev", "api-0", "api")]["mem"]["max"], 300.0)
        self.assertEqual(stats[("dev", "api-0", "api")]["cpu"]["samples"], 2)

        # -o custom-columns=POD,SAMPLES no debe lanzar IndexError
        args_samples = parse_args(["-n", "dev", "-o", "custom-columns=POD,SAMPLES", "--no-color"])
        analyzer = KRCAnalyzer(args_samples)
        self.assertTrue(analyzer.include_history)
        out = io.StringIO()
        with patch.object(KubectlClient, "get_pods", return_value={"items": [pod]}), \
             patch.object(KubectlClient, "get_metrics", return_value={}), \
             patch.object(HistoryAnalyzer, "collect", return_value=stats), \
             redirect_stdout(out):
            rc = analyzer.analyze()
        self.assertEqual(rc, 0)
        self.assertIn("SAMPLES", out.getvalue())
        self.assertIn("2", out.getvalue())

        # has_history detecta fila cuando sólo MEM_AVG tiene dato
        args_color = parse_args(["-n", "dev", "--history"])
        analyzer_color = KRCAnalyzer(args_color)
        row = [
            "dev", "api-0", "api", "-", "100m", "500m", "-", "128Mi", "512Mi",
            "Running", 0, "10.0.0.1", "node-1",
            "-", "-", "-", "450Mi", "-", "-", "10",
        ]
        colored = analyzer_color._apply_colors(row)
        self.assertIn(ResourceColorizer.RED, colored[16])


if __name__ == "__main__":
    unittest.main()
