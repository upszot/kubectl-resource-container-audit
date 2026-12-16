# Changelog

## Version 6.2.1
- [X] Added:
  - **Documentación modular en `doc/`**: nuevas guías dedicadas para instalación
    (`doc/installation.md`), uso y ejemplos (`doc/usage-and-examples.md`), análisis
    histórico con Prometheus (`doc/prometheus-history.md`), exportación de reportes
    (`doc/exporting.md`) y desarrollo/CI (`doc/development.md`).
  - **GIF animado de demostración (`.img/krca-demo.gif`)** y capturas renovadas
    (`.img/krca--help.png`, `.img/krca-example.png`,
    `.img/prometheus/krca-prometheus_01.png`) generadas desde salidas reales
    sanitizadas.
- [X] Changed & FIX:
  - **Restaurado estilo visual en `--help` (`krca/cli.py`, `krca/__main__.py`)**:
    vuelven el título en cian, encabezados en negrita y la leyenda con íconos de
    colores (`🟢 🟡 🔴 🟣 🔵`), respetando `--no-color` y `NO_COLOR`.
  - Renovado `README.md` como portada concisa con badge de CI, GIF animado, inicio
    rápido e índice hacia `doc/`.
  - Incluido `/doc` en el `sdist` de `pyproject.toml`.

## Version 6.2.0
- [X] Added:
  - **Filtro por labels (`-l`, `--selector EXPR`)**: filtra pods y métricas del lado del
    API server (`kubectl get pods -l` y `kubectl top pods -l`) y hereda el filtro
    automáticamente en el análisis histórico (`--history`).
  - **Filtro por nodo (`--node NODE`) y `--field-selector EXPR`**: filtra contenedores
    corriendo en un nodo específico (`spec.nodeName=<NODE>`) o por cualquier field
    selector de Kubernetes (`status.phase=Running`, `status.phase!=Succeeded`, etc.),
    combinables entre sí.
  - **Ordenamiento numérico (`--sort-by COLUMN` y `--asc`)**: ordena por valor numérico
    real (descendente por defecto, igual que `kubectl top pods --sort-by=cpu`) para
    `cpu`, `memory`/`mem`/`ram`, `req_cpu`, `lim_cpu`, `req_mem`, `lim_mem`, `restarts`,
    columnas de texto y columnas históricas (`cpu_avg`, `cpu_p95`, `cpu_max`, `mem_avg`,
    `mem_p95`, `mem_max`, `samples`, activando `--history` automáticamente). Los valores
    faltantes (`-`, `<none>`) siempre se ubican al final.
  - **Top N (`--top N`)**: limita la salida a las primeras `N` filas tras ordenar,
    preservando encabezados y exportaciones (`.txt`, `.html`, `.pdf`).
  - **Fila de totales (`--sum`)**: agrega una fila `TOTAL` al final con la suma numérica
    de CPU, memoria, requests, limits, reinicios y métricas históricas de las filas
    mostradas (compatible con `--number`, HTML y PDF).
  - **Soporte multi-cluster (`--context CTX` y `--kubeconfig PATH`)**: permite auditar
    otros clusters/contextos sin cambiar el contexto activo, propagándose a `kubectl` y
    a `PrometheusClient`.
  - **Sin encabezados (`--no-headers`)**: omite la fila de encabezados en terminal,
    `.txt`, `.html` y `.pdf` para facilitar su uso en scripts y pipes.
  - `tests/test_filters_sort.py`: tests unitarios completos para todos los nuevos flags.

## Version 6.1.10
- [X] FIX:
  - **Instalador v7.3 (`install.sh`) — permisos en servidores endurecidos (`umask 0077`/`0027`)**:
    - Se fija `umask 022` al inicio del script para que `$INSTALL_DIR`, `$BIN_DIR`,
      `venv/`, `VERSION` y los paquetes instalados por `pip` nazcan accesibles para
      usuarios no-root.
    - Nueva función `fix_permissions()` bajo principio de mínimo privilegio (repara
      también instalaciones previas): `755` en directorios y scripts ejecutables,
      `644` en archivos de código/documentación (sin `+x`), y `chmod -R a+rX` en
      `venv/` (otorga `+x` solo a directorios y binarios ejecutables, manteniendo los
      `.py` en `644`).
    - `verify_install()` y `--doctor` ahora validan permisos de lectura/travesía para
      usuarios no-root; al instalar con `sudo`, `verify_install()` comprueba además la
      ejecución real de `kubectl-krca --version` como `$SUDO_USER`.
- [X] Added:
  - `tests/test_installer.py`: pruebas automatizadas del instalador ejecutado bajo
    `umask 0077`, reparación de un `venv` previo en `700`/`600` y detección en
    `--doctor`.

## Version 6.1.9
- [X] Added:
  - **Suite de tests automatizados (`tests/`)**: pruebas unitarias con `unittest`
    (sin dependencias externas; ejecutables con `python3 -m unittest discover -s tests -v`)
    cubriendo `utils`, `colorizer`, `kubectl`, `prometheus`, `history`, `exporter`,
    `cli` y `__main__`.
  - **Workflow de CI (`.github/workflows/ci.yml`)**: ejecuta los tests en matriz
    Python `3.12`, `3.13` y `3.14`, valida sintaxis de scripts shell y verifica la
    construcción e instalación del wheel en cada push y Pull Request hacia `master`.
- [X] Changed & FIX:
  - **Release automático al mergear a `master` (`.github/workflows/release.yml`)**:
    - Se dispara al hacer `push` en `master` (cuando `VERSION` no tiene tag todavía),
      al pushear un tag `v*` o manualmente vía `workflow_dispatch`.
    - Corre la suite de tests antes de empaquetar y publicar en PyPI.
    - Crea automáticamente el tag `v<VERSION>` y el **GitHub Release** con las notas
      extraídas de `Changelog.md`.
    - Corrige el job `update-homebrew`: ahora espera a `publish`, consulta la API de
      PyPI para obtener la URL y el `sha256` reales del `sdist`, usa la plantilla
      actualizada de `packaging/homebrew/Formula/krca.rb` (solo `tabulate`) y hace
      commit/push limpio en `upszot/homebrew-krca` mediante `secrets.HOMEBREW_TAP_TOKEN`
      (con aviso no bloqueante si el secret aún no fue configurado).
  - Documentada la configuración de PyPI Trusted Publishing y `HOMEBREW_TAP_TOKEN` en
    `packaging/homebrew/README.md`, y ejecución de tests en `README.md`.

## Version 6.1.8
- [X] Security & FIX:
  - **Exportación HTML/PDF segura y estructurada (`krca/exporter.py`, `krca/core.py`)**:
    - `Exporter.export()` recibe ahora `headers`, `rows` y `show_index` directamente
      desde `KRCAnalyzer`, evitando re-parsear texto tabulado y corrigiendo el desfase
      de columnas con `--number` o valores con espacios.
    - Nuevo conversor `_ansi_to_html()` con escape HTML (`html.escape()`): los valores
      `<none>` vuelven a mostrarse correctamente en HTML/PDF y se previene XSS.
    - Corregido el cierre balanceado de `<span>` en códigos ANSI (`\033[0m`) y añadido
      soporte para negrita (`\033[1m`).
    - Los reportes PDF ya no incluyen grips ni JavaScript de redimensionamiento, y la
      regla `@page` se genera dinámicamente (`portrait` / `landscape`) según
      `--landscape` en lugar de quedar fija en `styles.css`.
  - **Fix JS en `krca/resize.js`**: corregido `querySelector` → `querySelectorAll`
    sobre la primera fila de datos (evitaba `TypeError: firstRowCells.forEach is not a function`).
  - **Errores y códigos de salida**:
    - Sobrescribir un archivo existente sin `--force` ahora lanza `FileExistsError` y
      devuelve código de salida `1` (en lugar de `0`).
    - Los errores fatales y advertencias de columnas se imprimen por `stderr` (sin
      mensajes duplicados) y respetan `--no-color`.
  - **CLI (`krca/cli.py`, `krca/__main__.py`)**:
    - Eliminada la mutación `argv.insert(1, '--')` en `parse_args()` que rompía la
      invocación programática con `-n <namespace>`.
    - Validación estricta de `-o/--output`, umbrales (`--warning-pct`, `--danger-pct`,
      `--diff-pct`, `--underuse-pct`) mediante `KRCAUtils.validate_thresholds()`, y
      `--prometheus-timeout > 0`.
    - Corregido el typo `"Umbles configurables:"` → `"Umbrales configurables:"` en la
      ayuda.
    - `__main__.main(argv)` ya no muta `sys.argv`.
- [X] Changed:
  - Respetada la variable de entorno `NO_COLOR` para desactivar salida coloreada en
    terminal/texto (manteniendo colores en pipes por defecto y en reportes HTML/PDF
    salvo `--no-color`).
  - Exportación `.txt` con `encoding='utf-8'` explícito.

## Version 6.1.7
- [X] Security & FIX:
  - **Ejecución segura de `kubectl` (`krca/kubectl.py`)**: `KubectlClient.execute()`
    ahora ejecuta comandos como lista de argumentos con `shell=False`, timeout
    configurable (`60s`) y mensajes claros ante `FileNotFoundError` o `TimeoutExpired`,
    eliminando el riesgo de inyección de comandos.
  - **Métricas multi-namespace (`-A`)**: `KubectlClient.get_metrics()` ahora indexa por
    `(namespace, pod)` en lugar de solo `pod`, evitando colisiones cuando dos namespaces
    tienen pods con el mismo nombre (p. ej. StatefulSets).
  - **Estado y reinicios por contenedor (`krca/kubectl.py`, `krca/core.py`)**: nuevo
    `KubectlClient.get_container_status()` para reportar el estado y `restartCount`
    individual de cada contenedor en pods multi-contenedor, con fallback a `status.phase`
    para pods sin `containerStatuses` (ej. `Pending`).
  - **Crash con `-o custom-columns=...,SAMPLES`**: corregida la detección de
    `include_history` en `KRCAnalyzer` para incluir `SAMPLES` (evitando `IndexError`) y
    ampliada la comprobación `has_history` a todas las columnas históricas (`row[13:19]`).
  - **Unidades de memoria**: unificada la validación/normalización en
    `krca.utils.normalize_memory_usage()` soportando todas las unidades estándar de
    Kubernetes (`Ki/Mi/Gi/Ti/Pi/Ei`, `k/K/M/G/T/P/E`, bytes).
  - **Soporte HTTPS/HTTP en Prometheus (`krca/prometheus.py`)**: detección automática
    del esquema según nombre/puerto del servicio (p. ej. OpenShift `thanos-querier:9091`
    y `prometheus-k8s:9091`) con fallback automático entre `https:` y `http:`.
  - **Escape seguro de labels PromQL**: añadido `escape_promql_label()` al construir
    selectores de namespace en `HistoryAnalyzer`.
- [X] Performance:
  - Eliminado el problema N+1 de `get_current_namespace()` en `get_metrics()` y
    `KRCAnalyzer`: el namespace efectivo se resuelve una sola vez por ejecución.
  - `HistoryAnalyzer` ahora filtra en Prometheus por el namespace efectivo del contexto
    cuando se ejecuta `--history` sin `-n` ni `-A`, evitando descargar series de todo el
    cluster.
  - Paralelización con `ThreadPoolExecutor` de `get_pods` + `get_metrics` y de las
    consultas históricas de CPU + memoria a Prometheus.

## Version 6.1.6
- [X] FIX:
  - **Colorización de umbrales (`krca/colorizer.py`)**: corregido el orden de evaluación
    en `_color_resource()` para que `--danger-pct` y `--warning-pct` se evalúen antes del
    rango verde (`request <= uso <= limit`), evitando mostrar en verde contenedores con
    uso crítico. Además, `--diff-pct` ya no sobrescribe el color rojo de `limit` cuando el
    consumo supera el límite.
  - **Validación de wheel en CI (`.github/workflows/release.yml`)**: corregida la
    condición invertida (`if n not in names`) al verificar que `styles.css`, `resize.css`
    y `resize.js` estén incluidos en el paquete construido.
  - Corregido el typo de licencia en `krca/__init__.py` (`GLP3.0` → `GPL-3.0-or-later`).
- [X] Removed:
  - Eliminada la dependencia Python sin uso `kubernetes` (y la línea obsoleta de
    `dataclasses`) de `pyproject.toml`, `requirements.txt` y la fórmula de Homebrew
    (`packaging/homebrew/Formula/krca.rb`), dejando únicamente `tabulate`.
  - Eliminado `krca/models.py` (modelos de datos no utilizados) y sus exportaciones en
    `krca/__init__.py`.
  - Eliminados métodos, funciones e imports sin uso (`_init_package`,
    `calculate_percentage_diff`, `parse_resource_value` duplicados en `utils.py` y
    `colorizer.py`, `human_readable_size`, `get_resource_difference`,
    `KubectlClient.check_connection`, bloque de autodetección redundante en
    `PrometheusClient.resolve`, import `tabulate` en `exporter.py` y `Union` en
    `kubectl.py`).
- [X] Changed:
  - Precompilada la expresión regular ANSI en `ResourceColorizer.strip_colors()`.
  - Actualizados `install.sh`, `README.md` y `packaging/homebrew/README.md` para reflejar
    la estructura limpia y la dependencia única `tabulate`.

## Version 6.1.5
- [X] Added:
  - Nueva columna histórica `MEM_P95` (percentil 95 de memoria RAM, en MiB),
    disponible con `--history` tanto en la vista simple como con `-o wide`.
  - Orden de las columnas históricas: `CPU_AVG`, `CPU_P95`, `CPU_MAX`,
    `MEM_AVG`, `MEM_P95`, `MEM_MAX`.
- [X] FIX:
  - `MEM_P95` se colorea con la misma regla de pico que el resto del histórico
    y se acepta en `-o custom-columns`.
  - Corregido el relleno de filas sin datos históricos, que descuadraba la
    vista `-o wide`.

## Version 6.1.4
- [X] Added:
  - `--history` ahora muestra columnas base + `STATUS` + `RESTARTS` + columnas históricas cuando se usa sin `-o wide`, en el orden: `NAMESPACE,POD,CONTAINER,CPU,REQ_CPU,LIM_CPU,MEMORY,REQ_MEM,LIM_MEM,STATUS,RESTARTS,CPU_AVG,CPU_P95,CPU_MAX,MEM_AVG,MEM_MAX`.
  - `--history` con `-o wide` muestra todas las columnas incluyendo `SAMPLES, NODE_IP, NODE`.
  - Se eliminó la necesidad de especificar `-o wide` al usar `--history`.
- [X] Changed:
  - El mensaje de ayuda de `--history` ahora refleja que funciona sin `-o wide` y muestra `STATUS/RESTARTS` en vista básica, o `STATUS/RESTARTS/SAMPLES/NODE` en vista wide.

## Version 6.1.3
- [X] Changed:
  - `--history` ya no activa `-o wide`: agrega `CPU_AVG`, `CPU_P95`, `CPU_MAX`,
    `MEM_AVG` y `MEM_MAX` a la tabla base.
  - Con `-o wide --history` se muestran todas las columnas en este orden:
    `NAMESPACE`, `POD`, `CONTAINER`, `CPU`, `REQ_CPU`, `LIM_CPU`, `MEMORY`,
    `REQ_MEM`, `LIM_MEM`, `STATUS`, `RESTARTS`, `CPU_AVG`, `CPU_P95`,
    `CPU_MAX`, `MEM_AVG`, `MEM_MAX`, `SAMPLES`, `NODE_IP`, `NODE`.
  - `SAMPLES` se muestra sólo en la vista `-o wide`.
- [X] FIX:
  - Eliminada la duplicación de `RESTARTS` y unificado el orden de
    `NODE_IP`/`NODE` al combinar `-o wide` con `--history`.

## Version 6.1.2
- [X] FIX:
  - **Versión mostrada por `kubectl krca`**: el wrapper ahora antepone
    `$INSTALL_DIR` a `PYTHONPATH` también en modo venv, por lo que el código
    instalado tiene prioridad sobre cualquier copia de `krca` que haya quedado
    en el `site-packages` del venv, del usuario o de pipx/Homebrew.
  - **Resolución de versión determinista**: `krca/__init__.py` lee el `VERSION`
    de la instalación (o `KRCA_VERSION_FILE`) y sólo usa la metadata de
    `importlib.metadata` cuando el paquete se carga realmente desde
    `site-packages`/`dist-packages`.
  - **Instalador 7.2**:
    - Valida que el `VERSION` copiado coincida con el del código fuente.
    - Purga distribuciones `krca` residuales del venv antes de instalar.
    - Verifica la versión con el comando real, sin forzar `PYTHONPATH`.
    - Detecta otros binarios `kubectl-krca` con prioridad en el `PATH` y muestra
      cuál se está usando y cuál es el instalado.
    - Nueva opción `--doctor` para diagnosticar una instalación existente sin
      reinstalar (`sudo ./install.sh --doctor`).
    - El resumen final muestra el binario, la ruta instalada y la versión que
      reporta `kubectl krca`.
  - `scripts/krca` antepone el directorio del paquete en `sys.path` antes de
    importar, evitando mezclas con copias externas.
  - El `--help` ahora informa el default real de `--history-step` (`5m`).

## Version 6.1.1
- [X] FIX:
  - `--history` activa automáticamente el formato `wide` cuando no se indica
    otro formato de salida.
  - `parser.set_defaults(wide_output=False)` evita errores cuando se usa
    `--history` sin `-o wide`.
  - `VERSION` actualizado a `6.1.1`.

## Version 6.1
- [X] Added:
  - **Default de `--history-step`**: el paso de muestreo histórico ahora default a `5m` en lugar de `None`/automático.
  - **Default de `--history-window`**: la ventana histórica ahora default a `7d` en lugar de `24h`.
  - **Auto-detección de Prometheus**: `krca` puede descubrir automáticamente el servicio de Prometheus usando los nombres sugeridos (`prometheus`, `thanos-querier`) y namespaces estándar (`monitoring`, `openshift-monitoring`, `prometheus`, `observability`), por lo que `krca --history` ahora funciona sin necesidad de especificar `--prometheus-namespace` ni `--prometheus-service`.
  - **Workflow de release**: `.github/workflows/release.yml` construye `sdist` y `wheel`, valida artefactos y publica en PyPI con Trusted Publishing al crear un tag `v*` (o manualmente).
- [X] FIX:
  - `scripts/krca` ya no puede fallar con `UnboundLocalError` si `parse_args()` lanza una excepción: `args` se inicializa antes del bloque `try`.
  - La versión reportada por el paquete ahora es `6.0`, consistente con [`VERSION`](./VERSION) y la rama `v6.0`.

## Version 6.0
    se publica como `krca` y se puede instalar con `pip install krca` o
    `pipx install krca`.
  - **Entry points estándar**: `krca` y `kubectl-krca` se generan
    automáticamente al instalar el paquete. La lógica se movió de
    `scripts/krca` a `krca/__main__.py`; el script del repositorio ahora sólo
    delega en ella. También funciona `python -m krca`.
  - **Distribución vía Homebrew**: fórmula para el tap `upszot/homebrew-krca`,
    instalable con `brew install upszot/krca/krca`. Incluye la fórmula con sus
    recursos ya generados y las instrucciones para publicar/actualizar el tap.
    La fórmula fija `kubernetes` 36.x porque desde 37 incorpora `pydantic`
    (compilación Rust/maturin) y complica el build desde sdist.
  - **Workflow de release**: `.github/workflows/release.yml` construye `sdist`
    y wheel, valida la versión y publica en PyPI con Trusted Publishing al
    crear un tag `v*` (o manualmente).
  - La versión del paquete instalado por pip/Homebrew se resuelve con
    `importlib.metadata` cuando el archivo `VERSION` no está presente.
- [X] FIX:
  - `scripts/krca` ya no puede fallar con `UnboundLocalError` si `parse_args()`
    lanza una excepción: `args` se inicializa antes del bloque `try`.
  - La versión reportada por el paquete ahora es `6.0`, consistente con
    [`VERSION`](./VERSION) y la rama `v6.0`.

## Version 5.1
- [X] Added:
  - **Versión centralizada**: nueva fuente única de verdad en el archivo
    [`VERSION`](./VERSION). El paquete Python (`krca.__version__`), el instalador,
    la verificación posterior y `krca --version` leen ese valor, evitando
    actualizar la versión en varios archivos.
  - **Instalador 7.1**: reescritura completa del instalador (incluye las mejoras
    7.0) con lectura de `VERSION`, copia del archivo a la instalación y
    comparación de la versión esperada contra la reportada por el comando.
  - **Instalación desde un solo archivo**: se descarga el archivo comprimido de
    la rama/tag en lugar de pedir cada archivo por separado. Esto incluye
    `krca/styles.css`, `krca/resize.css` y `krca/resize.js`, que el instalador
    anterior no descargaba y eran necesarios para exportar HTML/PDF.
  - **Entorno virtual aislado**: las dependencias Python se instalan en
    `$INSTALL_DIR/venv` y ya no se modifican los paquetes globales del sistema.
  - **Instalación local/offline** con `--source DIR` (desde un checkout).
  - **Opciones de instalación**: `--prefix`, `--bin-dir`, `--branch`,
    `--no-deps`, `--uninstall`, `--yes` y `--help`.
  - **Verificación real** al finalizar: importa el paquete y ejecuta
    `kubectl-krca --version`, comparando con la versión de `VERSION`.
  - Chequeos de Python, `venv`, `curl`, `tar`, `kubectl` y `wkhtmltopdf`, con
    mensajes claros cuando falta algo.
  - Instalación **idempotente** y preparada en un directorio temporal, para no
    romper una instalación existente si la descarga o las dependencias fallan.
- [X] FIX:
  - Corregida la versión reportada por el paquete: ahora `krca --version` muestra
    `5.1`, consistente con la rama actual, en lugar de `4.5`.
  - La rama por defecto del instalador ahora es `master` (antes apuntaba a
    `v4.4`, por lo que se instalaba código desactualizado).
  - `curl` ahora falla ante errores HTTP (`-f`) y reintenta la descarga.
  - Se usa `python3 -m pip` en lugar de `pip`, evitando ambigüedades con Python 2.
  - El wrapper resuelve symlinks, por lo que funciona con cualquier `--prefix`.
  - Se elimina la necesidad de configurar `PYTHONPATH` global y se limpian los
    restos de instalaciones anteriores (`/etc/profile.d/krca.sh` y líneas del
    `.bashrc`).
  - El desinstalador valida que los symlinks apunten a KRCA antes de borrarlos,
    y ya no elimina archivos ajenos.

## Version 4.5
- [X] Added:
  - **Análisis histórico con Prometheus**: nuevo modo `--history` que consulta el
    Prometheus (kube-prometheus-stack) del mismo cluster y agrega las columnas
    `CPU_AVG`, `CPU_P95`, `CPU_MAX`, `MEM_AVG`, `MEM_MAX` y `SAMPLES` a la vista `-o wide`.
  - **Descubrimiento automático** del servicio de Prometheus y consulta a través del
    proxy del API server de Kubernetes (sin port-forward ni credenciales extra).
    Se puede forzar con `--prometheus-namespace`, `--prometheus-service` y
    `--prometheus-timeout`.
  - **Ventana y paso configurables** con `--history-window` (default `24h`) y
    `--history-step` (automático, ~300 puntos por serie).
  - **Colores históricos**: mismas reglas que el modo live, evaluando CPU con el
    promedio y memoria con el pico (riesgo de OOMKill).
  - Soporte de las nuevas columnas en `-o custom-columns` y en la exportación a
    `.txt`, `.html` y `.pdf`.
  - Nuevos módulos `krca/prometheus.py` y `krca/history.py` (agregados al instalador).
- [X] FIX:
  - `-o custom-columns` ahora colorea cada dato según su columna real (antes usaba
    la posición del header personalizado).
  - `requests`/`limits` ausentes se marcan en amarillo también cuando el uso no
    está disponible (antes quedaban en blanco).
  - La infrautilización severa (`< underuse-pct` del request) ahora se marca en azul;
    antes la regla de púrpura la dejaba inalcanzable.
  - **Comparación incorrecta de CPU (cores vs milicores)**: se corrigió la
    conversión de CPU para que los cores enteros se normalicen a milicores antes
    de compararlos contra el uso real. Antes, `parse_resource_value()` sólo
    multiplicaba por 1000 los valores con punto decimal (`"1.5"` → 1500) y dejaba
    un entero como `"1"` en 1, por lo que `1882m` de uso contra un límite de `2`
    se marcaba en rojo aunque fuera normal. Ahora el parseo separa CPU (siempre a
    milicores) y memoria (a Mi); en v6.0 la lógica equivalente vive en
    `KRCAUtils.parse_cpu_to_millicores()` y `KRCAUtils.parse_memory_to_mib()`.
  - `kubectl top` se ejecuta una sola vez por auditoría (antes una vez por pod).

## Version 4.4
- [X] FIX:
  - Todas las mejoras son del instalador.
    - **Dependencias completas**: requirements.txt actualizado con todas las dependencias necesarias
    - **Instalación global**: Dependencias instaladas para todos los usuarios del sistema
    - **Configuración automática de PYTHONPATH**: Se crea `/etc/profile.d/krca.sh` para todos los usuarios
    - **Permisos corregidos**: Directorios y archivos con permisos 755 en lugar de 700
  
## Version 4.3
  - [X] FIX:
    - **Instalador mejorado**: Ahora funciona independientemente del directorio actual
    - Se agregó `krca-wrapper.sh` para configurar automáticamente el PYTHONPATH
    - Los symlinks ahora apuntan al wrapper en lugar del script Python directamente
  - [X] BUG:
    - **Resuelto**: El script ahora funciona correctamente desde cualquier path

## Version 4.2
  - [X] Added:
    - permite hacer resize de las columnas en el html

## Version 3.8
 - [x] Added:
    - Opción `--version` para mostrar la versión de la aplicación

## Version 3.7
 - [x] Added:
    - Soporte mejorado para exportación a HTML/PDF
    - Opción `--landscape` para orientación horizontal en PDF
    - Eliminación automática de códigos ANSI en headers para exportación
    - Opción `--force` para sobrescribir archivos existentes
 - [x] FIX:
    - Corrección de funciones faltantes que causaban errores
    - Mejora en el formato de tablas para exportación
    - Reemplazado `text=True` por `universal_newlines=True` en `subprocess.check_output()` para soportar Python 3.6.8 (Gracias **@miguel**)
 - [x] BUG:
    - Solucionado problema con códigos ANSI en headers de archivos exportados
    - Corregido error al verificar dependencias para PDF

## Version 3.4
 - [ ] Added:
    - output  custom-columns
 - [ ] FIX:
    - 
 - [ ] BUG:
    - la opcion de debug dejo de funcionar


## Version 3.0
 - [ ] Added:
   - set --color as default
 - [ ] FIX:
  - fix color on request_memory


## Version 2.0

### Added:
- Nuevo nombre oficial: **Kubernetes Resource Container Audit (KRCA)**.
- Alias soportado: `kubectl krca`.
- Soporte para colores según consumo y configuración:
  - 🔴 **Rojo**:
    - Uso > `danger-pct` (columnas CPU/MEMORY).
    - Uso > Limit (columnas LIM_CPU/LIM_MEM).
    - Estado `CrashLoopBackOff`.
  - 🟡 **Amarillo**:
    - `warning-pct` < Uso < `danger-pct` (columnas CPU/MEMORY).
    - `requests` no definidos (columnas REQ_CPU/REQ_MEM).
    - `limits` no definidos (columnas LIM_CPU/LIM_MEM).
    - Estado: `Terminated: Completed`.
  - 🟢 **Verde**:
    - Uso normal entre request y limit.
    - Estado: `Running`.
  - 🔵 **Azul**:
    - Otros estados (`Waiting`, `Terminated`, etc.).
    - Infrautilización severa (uso < `underuse-pct`).
  - 🟣 **Púrpura**:
    - Gran diferencia entre request y limit (LIM_CPU/LIM_MEM si `limit/request > diff-pct`).

### Changed:
- Vista principal muestra: NAMESPACE, POD, CONTAINER, CPU, REQ_CPU, LIM_CPU, MEMORY, REQ_MEM, LIM_MEM.
- Agregada opción `-o wide` para mostrar columnas adicionales: STATUS y RESTARTS.
- Mejora de formato para salida coloreada y legible.
- Argumentos CLI más robustos y descriptivos.

### CLI Options:
- `-A`, `--all-namespaces`: Mostrar recursos en todos los namespaces.
- `-n`, `--namespace`: Especificar un namespace.
- `--number`: Mostrar número de fila.
- `--debug`: Mostrar tablas de depuración.
- `--color`: Habilitar salida coloreada.
- `-o wide`: Salida extendida.
- `--warning-pct PCT`: Porcentaje para advertencia (default: 60).
- `--danger-pct PCT`: Porcentaje para peligro (default: 75).
- `--diff-pct PCT`: Porcentaje de diferencia entre request y limit para marcar en púrpura (default: 300).
- `--underuse-pct PCT`: Umbral de infrautilización para marcar en azul (default: 5).
- `--output-file FILE`: Guardar salida en archivo (soporta .txt, .html, .pdf).
- `--force`: Sobrescribir archivo existente.
- `--landscape`: Orientación horizontal para PDF.


### Description:
Este plugin de `kubectl` audita el uso de recursos de los contenedores en un cluster Kubernetes/OpenShift, resaltando en colores posibles problemas de consumo y configuración para facilitar su detección.
