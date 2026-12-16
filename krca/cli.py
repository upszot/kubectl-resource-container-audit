#!/usr/bin/env python3
# krca/cli.py - Módulo para manejo de línea de comandos

import argparse
import os
import sys
from . import __version__
from .utils import KRCAUtils, parse_duration

# Valores por defecto para los umbrales
DEFAULT_WARNING_PCT = 60
DEFAULT_DANGER_PCT = 75
DEFAULT_DIFF_PCT = 300
DEFAULT_UNDERUSE_PCT = 5

# Ventana histórica por defecto
# Versión por defecto usada en --history-window: 7d (antes 24h)
DEFAULT_PROMETHEUS_TIMEOUT = 60

# Columnas históricas (requieren Prometheus)
HISTORICAL_COLUMNS = [
    'CPU_AVG', 'CPU_P95', 'CPU_MAX', 'MEM_AVG', 'MEM_P95', 'MEM_MAX', 'SAMPLES'
]

# Columnas disponibles para custom-columns y --sort-by
AVAILABLE_COLUMNS = [
    'NAMESPACE', 'POD', 'CONTAINER', 'CPU', 'REQ_CPU', 'LIM_CPU',
    'MEMORY', 'REQ_MEM', 'LIM_MEM', 'STATUS', 'RESTARTS', 'NODE_IP', 'NODE'
] + HISTORICAL_COLUMNS

# Alias amigables aceptados por --sort-by (normalizados a mayúsculas)
SORT_ALIASES = {
    'MEM': 'MEMORY',
    'RAM': 'MEMORY',
}

def create_parser():
    """Crea y configura el parser de argumentos"""
    parser = argparse.ArgumentParser(
        description=f"Kubernetes Resource Container Audit (KRCA) v{__version__}",
        add_help=False
    )
    parser.set_defaults(wide_output=False)
    
    # Grupo exclusivo para namespaces
    namespace_group = parser.add_mutually_exclusive_group()
    namespace_group.add_argument(
        "-A", "--all-namespaces",
        action="store_true",
        help="Mostrar recursos en todos los namespaces"
    )
    namespace_group.add_argument(
        "-n", "--namespace",
        help="Especificar un namespace particular"
    )
    
    # Opciones de visualización
    parser.add_argument(
        "--number",
        action="store_true",
        help="Mostrar números de fila"
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Mostrar tablas de depuración"
    )
    parser.add_argument(
        "--no-color",
        action="store_true",
        help="Deshabilitar salida coloreada"
    )
    parser.add_argument(
        "--no-headers",
        action="store_true",
        help="Omitir la fila de encabezados"
    )

    # Filtros y ordenamiento
    filter_group = parser.add_argument_group('Filtros y ordenamiento')
    filter_group.add_argument(
        "-l", "--selector",
        metavar="SELECTOR",
        help="Filtrar pods y métricas por label selector (ej: app.kubernetes.io/name=elastic-agent)"
    )
    filter_group.add_argument(
        "--node",
        metavar="NODE",
        help="Filtrar contenedores ejecutándose en un nodo específico"
    )
    filter_group.add_argument(
        "--field-selector",
        metavar="EXPR",
        help="Filtrar pods por field selector de kubectl (ej: status.phase=Running)"
    )
    filter_group.add_argument(
        "--sort-by",
        metavar="COLUMN",
        help="Ordenar por columna (descendente por defecto; ej: cpu, memory, restarts, mem_p95)"
    )
    filter_group.add_argument(
        "--asc",
        action="store_true",
        help="Orden ascendente (menor a mayor) al usar --sort-by"
    )
    filter_group.add_argument(
        "--top",
        type=int,
        metavar="N",
        help="Mostrar sólo las primeras N filas"
    )
    filter_group.add_argument(
        "--sum",
        action="store_true",
        help="Agregar una fila TOTAL con la suma de recursos al final"
    )

    # Conexión a Kubernetes
    cluster_group = parser.add_argument_group('Conexión a Kubernetes')
    cluster_group.add_argument(
        "--context",
        metavar="CTX",
        help="Contexto de kubeconfig a utilizar"
    )
    cluster_group.add_argument(
        "--kubeconfig",
        metavar="PATH",
        help="Ruta al archivo kubeconfig a utilizar"
    )
    
    # Formato de salida
    parser.add_argument(
        "-o", "--output",
        help="Formato de salida (wide|custom-columns=<columnas>)"
    )
    
    # Exportación a archivo
    parser.add_argument(
        "--output-file",
        help="Guardar salida en archivo (soporta .txt, .html, .pdf)"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Sobrescribir archivo existente"
    )
    parser.add_argument(
        "--landscape",
        action="store_true",
        help="Orientación horizontal para PDF"
    )
    
    # Opciones de ayuda y versión
    parser.add_argument(
        "-h", "--help",
        action="store_true",
        help="Mostrar mensaje de ayuda y salir"
    )
    parser.add_argument(
        "--version",
        action="store_true",
        help="Mostrar versión y salir"
    )
    
    # Umbrales configurables
    threshold_group = parser.add_argument_group('Umbrales configurables')
    threshold_group.add_argument(
        "--warning-pct",
        type=int,
        default=DEFAULT_WARNING_PCT,
        help=f"Porcentaje de warning (default: {DEFAULT_WARNING_PCT}%%)"
    )
    threshold_group.add_argument(
        "--danger-pct",
        type=int,
        default=DEFAULT_DANGER_PCT,
        help=f"Porcentaje de danger (default: {DEFAULT_DANGER_PCT}%%)"
    )
    threshold_group.add_argument(
        "--diff-pct",
        type=int,
        default=DEFAULT_DIFF_PCT,
        help=f"Porcentaje de diferencia para color púrpura (default: {DEFAULT_DIFF_PCT}%%)"
    )
    threshold_group.add_argument(
        "--underuse-pct",
        type=int,
        default=DEFAULT_UNDERUSE_PCT,
        help=f"Porcentaje para detectar infrautilización (default: {DEFAULT_UNDERUSE_PCT}%%)"
    )

    # Análisis histórico con Prometheus
    history_group = parser.add_argument_group('Análisis histórico (Prometheus)')
    history_group.add_argument(
        "--history",
        action="store_true",
        help="Agregar columnas históricas calculadas desde Prometheus (sin -o wide muestra STATUS/RESTARTS, con -o wide muestra STATUS/RESTARTS/SAMPLES/NODE)"
    )
    history_group.add_argument(
        "--history-window",
        default="7d",
        metavar="DUR",
        help=f"Ventana de análisis histórico (default: 7d; ej: 90m, 12h)"
    )
    history_group.add_argument(
        "--history-step",
        default="5m",
        metavar="DUR",
        help="Paso de muestreo histórico (default: 5m; ej: 90m, 12h)"
    )
    history_group.add_argument(
        "--prometheus-namespace",
        metavar="NS",
        help="Namespace del servicio de Prometheus (default: autodetección)"
    )
    history_group.add_argument(
        "--prometheus-service",
        metavar="NAME",
        help="Nombre del servicio de Prometheus (default: autodetección; acepta ns/nombre)"
    )
    history_group.add_argument(
        "--prometheus-timeout",
        type=int,
        default=DEFAULT_PROMETHEUS_TIMEOUT,
        metavar="SEC",
        help=f"Timeout de consulta a Prometheus en segundos (default: {DEFAULT_PROMETHEUS_TIMEOUT})"
    )

    return parser

def parse_custom_columns(spec):
    """Valida y parsea las columnas personalizadas"""
    if not spec or not spec.startswith('custom-columns='):
        return None
    
    columns_spec = spec.split('=', 1)[1]
    columns = [col.strip() for col in columns_spec.split(',') if col.strip()]
    
    # Validar columnas
    valid_columns = []
    for col in columns:
        if col in AVAILABLE_COLUMNS:
            valid_columns.append(col)
        else:
            print(
                f"Advertencia: Columna '{col}' no reconocida. "
                f"Columnas disponibles: {', '.join(AVAILABLE_COLUMNS)}",
                file=sys.stderr,
            )

    return valid_columns if valid_columns else None

def parse_args(argv=None):
    """Parse los argumentos de línea de comandos"""
    parser = create_parser()
    args = parser.parse_args(argv)

    # Validación adicional de formato de salida
    if args.output:
        if args.output.lower() == 'wide':
            args.wide_output = True
            args.custom_columns = None
        elif args.output.startswith('custom-columns='):
            args.wide_output = False
            args.custom_columns = parse_custom_columns(args.output)
            if not args.custom_columns:
                parser.error(
                    f"No se especificaron columnas válidas en '{args.output}'. "
                    f"Columnas disponibles: {', '.join(AVAILABLE_COLUMNS)}"
                )
        else:
            parser.error(
                f"Formato de salida no soportado: '{args.output}'. "
                "Use 'wide' o 'custom-columns=<columnas>'"
            )
    else:
        args.wide_output = False
        args.custom_columns = None

    # Validar umbrales
    if not KRCAUtils.validate_thresholds(
        args.warning_pct,
        args.danger_pct,
        args.diff_pct,
        args.underuse_pct,
    ):
        parser.error(
            "Umbrales inválidos: debe cumplirse "
            "0 <= --underuse-pct < --warning-pct < --danger-pct <= 1000 "
            "y 0 < --diff-pct <= 1000"
        )

    # Validar --sort-by
    if args.sort_by is not None:
        normalized = args.sort_by.strip().upper().replace('-', '_')
        normalized = SORT_ALIASES.get(normalized, normalized)
        if normalized not in AVAILABLE_COLUMNS:
            parser.error(
                f"Columna no válida para --sort-by: '{args.sort_by}'. "
                f"Columnas disponibles: {', '.join(AVAILABLE_COLUMNS)} (alias: mem, ram)"
            )
        args.sort_by = normalized
        if args.sort_by in HISTORICAL_COLUMNS:
            args.history = True

    # Validar --top
    if args.top is not None and args.top <= 0:
        parser.error("--top debe ser un entero positivo")

    # Validar timeout de Prometheus
    if args.prometheus_timeout <= 0:
        parser.error("--prometheus-timeout debe ser un entero positivo")

    # Validar duraciones del modo histórico
    try:
        parse_duration(args.history_window)
    except ValueError as e:
        parser.error(str(e))

    if args.history_step:
        try:
            parse_duration(args.history_step)
        except ValueError as e:
            parser.error(str(e))

    # Si se piden columnas históricas por custom-columns, activar el modo
    if args.custom_columns and any(col in HISTORICAL_COLUMNS for col in args.custom_columns):
        args.history = True

    return args

def show_help(use_color=None):
    """Muestra el mensaje de ayuda personalizado con colores e íconos."""
    if use_color is None:
        use_color = not bool(os.environ.get("NO_COLOR"))

    if use_color:
        from .colorizer import ResourceColorizer as C
        title = f"{C.BOLD}{C.CYAN}Kubernetes Resource Container Audit (KRCA) v{__version__}{C.RESET}"
        sec = lambda text: f"{C.BOLD}{text}{C.RESET}"
        c_green = f"{C.GREEN}Verde   {C.RESET}"
        c_yellow = f"{C.YELLOW}Amarillo{C.RESET}"
        c_red = f"{C.RED}Rojo    {C.RESET}"
        c_purple = f"{C.PURPLE}Púrpura {C.RESET}"
        c_blue = f"{C.BLUE}Azul    {C.RESET}"
    else:
        title = f"Kubernetes Resource Container Audit (KRCA) v{__version__}"
        sec = lambda text: text
        c_green = "Verde   "
        c_yellow = "Amarillo"
        c_red = "Rojo    "
        c_purple = "Púrpura "
        c_blue = "Azul    "

    help_text = f"""
{title}

{sec("Uso:")}
  kubectl resource-container-audit [OPCIONES]
  kubectl krca [OPCIONES]

{sec("Opciones:")}
  -h, --help            Muestra este mensaje de ayuda
  --version             Muestra la versión actual
  -A, --all-namespaces  Mostrar recursos en todos los namespaces
  -n, --namespace NAMESPACE
                        Especificar un namespace particular
  --number              Mostrar números de fila
  --debug               Mostrar tablas de depuración
  --no-color            Deshabilitar salida coloreada
  --no-headers          Omitir la fila de encabezados
  -o, --output FORMAT   Formato de salida (wide|custom-columns=<columnas>)
                        Ejemplo: -o custom-columns=NAMESPACE,POD,CPU,MEMORY
  --output-file FILE    Guardar salida en archivo (soporta .txt, .html, .pdf)
  --force               Sobrescribir archivo existente
  --landscape           Orientación horizontal para PDF

{sec("Filtros y ordenamiento:")}
  -l, --selector EXPR   Filtrar pods/métricas por label selector (ej: app=nginx)
  --node NODE           Filtrar contenedores corriendo en un nodo específico
  --field-selector EXPR Filtrar pods por field selector (ej: status.phase=Running)
  --sort-by COLUMN      Ordenar por columna numérica/texto (descendente por defecto;
                        ej: cpu, memory, req_cpu, restarts, mem_p95)
  --asc                 Invertir --sort-by a orden ascendente (menor a mayor)
  --top N               Limitar la salida a las primeras N filas
  --sum                 Agregar fila TOTAL con la suma de recursos al final

{sec("Conexión a Kubernetes:")}
  --context CTX         Contexto de kubeconfig a utilizar
  --kubeconfig PATH     Ruta al archivo kubeconfig a utilizar

{sec("Umbrales configurables:")}
  --warning-pct PCT     Porcentaje de warning (default: {DEFAULT_WARNING_PCT}%)
  --danger-pct PCT      Porcentaje de danger (default: {DEFAULT_DANGER_PCT}%)
  --diff-pct PCT        Porcentaje de diferencia (default: {DEFAULT_DIFF_PCT}%)
  --underuse-pct PCT    Porcentaje de infrautilización (default: {DEFAULT_UNDERUSE_PCT}%)

{sec("Análisis histórico (Prometheus):")}
  --history             Agregar columnas históricas desde Prometheus
                        (básico: +STATUS/RESTARTS; -o wide: +SAMPLES/NODE_IP/NODE)
  --history-window DUR  Ventana de análisis (default: 7d; ej: 90m, 12h, 7d)
  --history-step DUR    Paso de muestreo (default: 5m)
  --prometheus-namespace NS
                        Namespace del servicio de Prometheus
  --prometheus-service NAME
                        Servicio de Prometheus (acepta ns/nombre)
  --prometheus-timeout SEC
                        Timeout de consulta (default: {DEFAULT_PROMETHEUS_TIMEOUT}s)

{sec("Columnas disponibles para custom-columns:")}
  NAMESPACE, POD, CONTAINER, CPU, REQ_CPU, LIM_CPU, MEMORY, REQ_MEM, LIM_MEM,
  STATUS, RESTARTS, NODE_IP, NODE, CPU_AVG, CPU_P95, CPU_MAX, MEM_AVG,
  MEM_P95, MEM_MAX, SAMPLES

{sec("Sistema de colores (activado por defecto):")}
  🟢 {c_green} - Uso normal entre request y limit / Estado: Running
  🟡 {c_yellow} - Uso > warning-pct / Requests-limits sin definir / Completed
  🔴 {c_red} - Uso > danger-pct o > limit / Estado: CrashLoopBackOff
  🟣 {c_purple} - Uso < request / Gran diff requests-limits (> diff-pct)
  🔵 {c_blue} - Infrautilización (< underuse-pct) / Otros estados (Pending, Waiting)
"""
    print(help_text)
    return 0

