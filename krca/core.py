#!/usr/bin/env python3
# krca/core.py - Módulo principal completo

from concurrent.futures import ThreadPoolExecutor
import os
from tabulate import tabulate
import sys
import traceback
from typing import Dict, Any, List, Optional

from .cli import HISTORICAL_COLUMNS
from .kubectl import KubectlClient
from .colorizer import ResourceColorizer
from .exporter import Exporter
from .history import HistoryAnalyzer
from .prometheus import PrometheusError
from .utils import normalize_memory_usage, parse_cpu_to_millicores, parse_memory_to_mib


class KRCAnalyzer:
    """Clase principal para el análisis de recursos de Kubernetes"""

    # Orden fijo de todas las columnas que puede construir una fila.
    # La colorización se hace por nombre, de modo que -o custom-columns
    # siempre colorea el dato correcto.
    COLUMN_ORDER = [
        "NAMESPACE", "POD", "CONTAINER",
        "CPU", "REQ_CPU", "LIM_CPU",
        "MEMORY", "REQ_MEM", "LIM_MEM",
        "STATUS", "RESTARTS", "NODE_IP", "NODE",
        "CPU_AVG", "CPU_P95", "CPU_MAX", "MEM_AVG", "MEM_P95", "MEM_MAX", "SAMPLES",
    ]

    # Índices de columnas live/históricas dentro de COLUMN_ORDER
    LIVE_RESOURCE_HEADERS = ('CPU', 'REQ_CPU', 'LIM_CPU', 'MEMORY', 'REQ_MEM', 'LIM_MEM')
    CPU_COLUMNS = frozenset({'CPU', 'REQ_CPU', 'LIM_CPU', 'CPU_AVG', 'CPU_P95', 'CPU_MAX'})
    MEMORY_COLUMNS = frozenset({'MEMORY', 'REQ_MEM', 'LIM_MEM', 'MEM_AVG', 'MEM_P95', 'MEM_MAX'})
    INT_COLUMNS = frozenset({'RESTARTS', 'SAMPLES'})

    def __init__(self, args):
        self.args = args
        output_file = getattr(args, 'output_file', None)
        is_visual_export = bool(output_file and output_file.endswith(('.html', '.pdf')))
        no_color_env = bool(os.environ.get('NO_COLOR'))
        self.use_color = not args.no_color and (is_visual_export or not no_color_env)
        self.wide_output = bool(getattr(args, 'wide_output', False))
        self.custom_columns = getattr(args, 'custom_columns', None)
        self.sort_by = getattr(args, 'sort_by', None)
        self.history_requested = bool(getattr(args, 'history', False))
        # El histórico se calcula siempre que se pida --history. Con
        # custom-columns, sólo si se pidió alguna columna histórica o se
        # ordena por una columna histórica.
        self.include_history = self.history_requested
        self.headers = self._determine_headers()
        if self.custom_columns:
            self.include_history = self.history_requested and (
                any(header in HISTORICAL_COLUMNS for header in self.headers)
                or (self.sort_by in HISTORICAL_COLUMNS)
            )

    def _determine_headers(self) -> List[str]:
        """Define las columnas a mostrar basadas en los argumentos"""
        if self.custom_columns:
            return self.custom_columns

        # Columnas básicas por defecto
        base_headers = self.COLUMN_ORDER[:9]

        # Sin histórico: comportamiento clásico
        if not self.history_requested:
            if self.wide_output:
                return self.COLUMN_ORDER[:13]
            return base_headers

        # Con histórico y sin -o wide: base + STATUS + RESTARTS + histórico
        historical_headers = ["CPU_AVG", "CPU_P95", "CPU_MAX", "MEM_AVG", "MEM_P95", "MEM_MAX"]

        if not self.wide_output:
            return base_headers + ["STATUS", "RESTARTS"] + historical_headers

        # -o wide + --history: todas las columnas, con NODE al final.
        return (
            base_headers
            + ["STATUS", "RESTARTS"]
            + historical_headers
            + ["SAMPLES", "NODE_IP", "NODE"]
        )

    def _get_column_index(self, column_name: str) -> int:
        """Obtiene el índice de una columna por su nombre"""
        try:
            return self.COLUMN_ORDER.index(column_name)
        except ValueError:
            return -1

    # ------------------------------------------------------------------
    # Datos
    # ------------------------------------------------------------------
    def _history_values(self, stats: Dict[str, Dict]) -> List[str]:
        """Formatea los estadísticos históricos de un contenedor."""
        if not stats:
            return ['-', '-', '-', '-', '-', '-', '-']

        cpu = stats.get('cpu') or {}
        mem = stats.get('mem') or {}
        samples = max(int(cpu.get('samples', 0)), int(mem.get('samples', 0)))

        return [
            HistoryAnalyzer.format_millicores(cpu.get('avg')),
            HistoryAnalyzer.format_millicores(cpu.get('p95')),
            HistoryAnalyzer.format_millicores(cpu.get('max')),
            HistoryAnalyzer.format_mib(mem.get('avg')),
            HistoryAnalyzer.format_mib(mem.get('p95')),
            HistoryAnalyzer.format_mib(mem.get('max')),
            str(samples) if samples else '-',
        ]

    def _process_pod_data(self, pod: Dict[str, Any],
                          metrics: Dict[str, Any],
                          history_data: Dict[Any, Dict[str, Dict]]) -> List[List[str]]:
        """Procesa los datos de un pod y sus contenedores"""
        pod_data = []
        pod_name = pod["metadata"]["name"]
        namespace = pod["metadata"]["namespace"]

        node_ip, node_name = KubectlClient.get_node_info(pod)
        containers = KubectlClient.get_container_resources(pod)
        pod_metrics = metrics.get((namespace, pod_name), {})

        for container in containers:
            container_name = container["name"]
            status, restarts = KubectlClient.get_container_status(pod, container_name)
            container_metrics = pod_metrics.get(container_name, {})

            # Obtener métricas con validación
            cpu_usage = container_metrics.get("cpu", "-")
            memory_usage = normalize_memory_usage(container_metrics.get("memory", "-"))

            row = [
                namespace,
                pod_name,
                container_name,
                cpu_usage,
                container["req_cpu"],
                container["lim_cpu"],
                memory_usage,
                container["req_mem"],
                container["lim_mem"],
                status,
                restarts,
                node_ip,
                node_name,
            ]

            if self.include_history:
                stats = history_data.get((namespace, pod_name, container_name))
                row.extend(self._history_values(stats))

            pod_data.append(row)

        return pod_data

    # ------------------------------------------------------------------
    # Colores
    # ------------------------------------------------------------------
    def _apply_colors(self, row: List) -> List[str]:
        """Aplica colores a los datos según su estado"""
        if not self.use_color:
            return [str(item) for item in row]

        warnings = self.args.warning_pct
        danger = self.args.danger_pct
        diff = self.args.diff_pct
        underuse = self.args.underuse_pct

        # CPU y memoria actuales
        cpu_colors = ResourceColorizer.colorize_usage(
            row[3], row[6],   # CPU y MEMORY
            row[4], row[7],   # REQ_CPU y REQ_MEM
            row[5], row[8],   # LIM_CPU y LIM_MEM
            warnings, danger, diff, underuse
        )
        color_map = {
            "CPU": cpu_colors[0],
            "REQ_CPU": cpu_colors[1],
            "LIM_CPU": cpu_colors[2],
            "MEMORY": cpu_colors[3],
            "REQ_MEM": cpu_colors[4],
            "LIM_MEM": cpu_colors[5],
        }

        # Columnas históricas (si están presentes en la fila)
        has_history = len(row) >= len(self.COLUMN_ORDER) and any(
            value != '-' for value in row[13:19]
        )

        if has_history:
            history_colors = ResourceColorizer.colorize_historical(
                row[13], row[14], row[15],  # CPU_AVG, CPU_P95, CPU_MAX
                row[16], row[17], row[18],  # MEM_AVG, MEM_P95, MEM_MAX
                row[4], row[7],             # REQ_CPU, REQ_MEM
                row[5], row[8],             # LIM_CPU, LIM_MEM
                warnings, danger, diff, underuse
            )
            # Si hay datos históricos, REQ/LIM se evalúan con el uso histórico
            color_map.update(history_colors)

        colored_row = []
        for index, item in enumerate(row):
            if index >= len(self.COLUMN_ORDER):
                break

            header = self.COLUMN_ORDER[index]

            if header == "NAMESPACE":
                colored_row.append(f"{ResourceColorizer.colorize_namespace(item)}")
            elif header == "POD":
                colored_row.append(f"{ResourceColorizer.colorize_pod(item)}")
            elif header == "CONTAINER":
                colored_row.append(f"{ResourceColorizer.colorize_container(item)}")
            elif header in self.LIVE_RESOURCE_HEADERS or header in ResourceColorizer.HISTORICAL_COLUMNS:
                color = color_map.get(header, ResourceColorizer.WHITE)
                colored_row.append(f"{color}{item}{ResourceColorizer.RESET}")
            elif header == "STATUS":
                status_color, _ = ResourceColorizer.colorize_status(item, 0)
                colored_row.append(f"{status_color}{item}{ResourceColorizer.RESET}")
            elif header == "RESTARTS":
                try:
                    restarts_value = int(item)
                except (TypeError, ValueError):
                    restarts_value = 0
                _, restarts_color = ResourceColorizer.colorize_status("", restarts_value)
                colored_row.append(f"{restarts_color}{item}{ResourceColorizer.RESET}")
            elif header in ["NODE_IP", "NODE"]:
                colored_row.append(f"{ResourceColorizer.colorize_node(item)}")
            else:
                colored_row.append(str(item))

        return colored_row

    # ------------------------------------------------------------------
    # Histórico
    # ------------------------------------------------------------------
    def _collect_history(
        self,
        pods: List[Dict],
        namespace: Optional[str] = None,
    ) -> Dict[Any, Dict[str, Dict]]:
        """
        Obtiene las métricas históricas desde Prometheus. Si algo falla,
        se informa por stderr y se continúa con la tabla live.
        """
        try:
            return HistoryAnalyzer(self.args, namespace=namespace).collect(pods)
        except PrometheusError as e:
            message = f"Advertencia: no se pudo obtener el histórico de Prometheus: {e}"
            print(ResourceColorizer.yellow(message) if self.use_color else message,
                  file=sys.stderr)
            if getattr(self.args, 'debug', False):
                traceback.print_exc()
            return {}
        except Exception as e:  # Nunca romper la auditoría live
            message = f"Advertencia: error inesperado al consultar Prometheus: {e}"
            print(ResourceColorizer.yellow(message) if self.use_color else message,
                  file=sys.stderr)
            if getattr(self.args, 'debug', False):
                traceback.print_exc()
            return {}

    # ------------------------------------------------------------------
    # Filtros, ordenamiento y totales
    # ------------------------------------------------------------------
    def _build_field_selector(self) -> Optional[str]:
        """Combina --node y --field-selector en un único selector de campos."""
        parts = []
        node = getattr(self.args, 'node', None)
        field_selector = getattr(self.args, 'field_selector', None)
        if node:
            parts.append(f"spec.nodeName={node}")
        if field_selector:
            parts.append(field_selector)
        return ",".join(parts) if parts else None

    def _sort_key_value(self, column: str, value: Any):
        """Convierte el valor de una celda en una clave comparable (None si falta)."""
        if value is None:
            return None
        if column in self.CPU_COLUMNS:
            return parse_cpu_to_millicores(value)
        if column in self.MEMORY_COLUMNS:
            return parse_memory_to_mib(value)
        if column in self.INT_COLUMNS:
            try:
                return int(value)
            except (TypeError, ValueError):
                return None
        text = str(value).strip()
        if text in ('', '-', '<none>'):
            return None
        return text.lower()

    def _sort_rows(self, rows: List[List[Any]]) -> List[List[Any]]:
        """
        Ordena las filas según --sort-by (descendente por defecto, o ascendente
        con --asc). Los valores faltantes ('-' / '<none>') siempre van al final.
        """
        if not self.sort_by or not rows:
            return rows

        col_idx = self._get_column_index(self.sort_by)
        if col_idx == -1:
            return rows

        present = []
        missing = []
        for row in rows:
            raw_val = row[col_idx] if col_idx < len(row) else None
            key = self._sort_key_value(self.sort_by, raw_val)
            if key is None:
                missing.append(row)
            else:
                present.append((key, row))

        asc = bool(getattr(self.args, 'asc', False))
        present.sort(key=lambda item: item[0], reverse=not asc)
        return [row for _, row in present] + missing

    def _build_summary_row(self, rows: List[List[Any]]) -> List[str]:
        """Construye la fila TOTAL proyectada sobre self.headers."""
        totals: Dict[str, str] = {}
        summable = self.CPU_COLUMNS | self.MEMORY_COLUMNS | {'RESTARTS'}

        for col in self.headers:
            idx = self._get_column_index(col)
            if idx == -1:
                continue
            if col in self.CPU_COLUMNS:
                values = [
                    parsed
                    for row in rows
                    if idx < len(row)
                    for parsed in (parse_cpu_to_millicores(row[idx]),)
                    if parsed is not None
                ]
                totals[col] = HistoryAnalyzer.format_millicores(sum(values)) if values else "-"
            elif col in self.MEMORY_COLUMNS:
                values = [
                    parsed
                    for row in rows
                    if idx < len(row)
                    for parsed in (parse_memory_to_mib(row[idx]),)
                    if parsed is not None
                ]
                totals[col] = HistoryAnalyzer.format_mib(sum(values)) if values else "-"
            elif col == 'RESTARTS':
                total_restarts = 0
                for row in rows:
                    if idx < len(row):
                        try:
                            total_restarts += int(row[idx])
                        except (TypeError, ValueError):
                            pass
                totals[col] = str(total_restarts)
            elif col == 'SAMPLES':
                totals[col] = "-"

        label_col = next((h for h in self.headers if h not in summable and h != 'SAMPLES'), None)
        summary = []
        for h in self.headers:
            if h == label_col:
                cell = f"TOTAL ({len(rows)})"
            else:
                cell = totals.get(h, "")
            if self.use_color and cell:
                cell = ResourceColorizer.bold(cell)
            summary.append(cell)
        return summary

    # ------------------------------------------------------------------
    # Ejecución
    # ------------------------------------------------------------------
    def analyze(self) -> int:
        """Ejecuta el análisis completo y muestra los resultados"""
        try:
            context = getattr(self.args, 'context', None)
            kubeconfig = getattr(self.args, 'kubeconfig', None)
            label_selector = getattr(self.args, 'selector', None)
            field_selector = self._build_field_selector()

            effective_namespace = (
                None
                if self.args.all_namespaces
                else (
                    self.args.namespace
                    or KubectlClient.get_current_namespace(
                        context=context, kubeconfig=kubeconfig
                    )
                )
            )

            with ThreadPoolExecutor(max_workers=2) as executor:
                pods_future = executor.submit(
                    KubectlClient.get_pods,
                    effective_namespace,
                    self.args.all_namespaces,
                    label_selector,
                    field_selector,
                    context,
                    kubeconfig,
                )
                metrics_future = executor.submit(
                    KubectlClient.get_metrics,
                    effective_namespace,
                    self.args.all_namespaces,
                    label_selector,
                    context,
                    kubeconfig,
                )
                pods = pods_future.result()
                metrics = metrics_future.result()

            history_data = {}
            if self.include_history:
                history_data = self._collect_history(pods["items"], effective_namespace)

            all_data = []
            for pod in pods["items"]:
                all_data.extend(self._process_pod_data(pod, metrics, history_data))

            # Ordenar y aplicar --top antes de colorear y totalizar
            all_data = self._sort_rows(all_data)
            top_n = getattr(self.args, 'top', None)
            if top_n is not None:
                all_data = all_data[:top_n]

            colored_data = [self._apply_colors(row) for row in all_data]

            # Filtrar solo las columnas que queremos mostrar
            column_indices = [self._get_column_index(col) for col in self.headers]
            colored_data = [
                [row[i] for i in column_indices if i != -1]
                for row in colored_data
            ]

            has_summary = bool(getattr(self.args, 'sum', False) and all_data)
            if has_summary:
                colored_data.append(self._build_summary_row(all_data))

            include_headers = not getattr(self.args, 'no_headers', False)
            show_number = bool(getattr(self.args, 'number', False))
            if show_number and has_summary:
                tabulate_index: Any = [str(i) for i in range(len(all_data))] + [""]
            else:
                tabulate_index = show_number

            table_headers = (
                [
                    f"{ResourceColorizer.BOLD if self.use_color else ''}{h}{ResourceColorizer.RESET if self.use_color else ''}"
                    for h in self.headers
                ]
                if include_headers
                else ()
            )

            # Usar tablefmt="plain" para eliminar líneas de separación
            table_output = tabulate(
                colored_data,
                headers=table_headers,
                showindex=tabulate_index,
                tablefmt="plain"  # Formato sin líneas de separación
            )

            if hasattr(self.args, 'output_file') and self.args.output_file:
                Exporter.export(
                    table_output,
                    self.args.output_file,
                    self.use_color,
                    getattr(self.args, 'force', False),
                    getattr(self.args, 'landscape', False),
                    headers=self.headers,
                    rows=colored_data,
                    show_index=show_number,
                    include_headers=include_headers,
                    has_summary_row=has_summary,
                )
            else:
                print(table_output)

            return 0

        except Exception as e:
            prefix = (
                f"{ResourceColorizer.RED}Error:{ResourceColorizer.RESET}"
                if self.use_color
                else "Error:"
            )
            error_msg = f"{prefix} {str(e)}"
            if getattr(self.args, 'debug', False):
                debug_header = (
                    f"{ResourceColorizer.YELLOW}Debug info:{ResourceColorizer.RESET}"
                    if self.use_color
                    else "Debug info:"
                )
                error_msg += f"\n\n{debug_header}\n{traceback.format_exc()}"
            print(error_msg, file=sys.stderr)
            return 1


def analyze_resources(args) -> int:
    """Función principal para iniciar el análisis"""
    return KRCAnalyzer(args).analyze()
