# 🛠️ Desarrollo, Tests y CI/CD

## Estructura del proyecto

```text
kubectl-resource-container-audit/
├── VERSION                     # Versión actual (fuente única de verdad)
├── pyproject.toml              # Empaquetado para PyPI (Hatchling)
├── requirements.txt            # Dependencia única en runtime (tabulate)
├── install.sh                  # Instalador Linux (venv aislado, umask-safe, --doctor)
├── uninstall.sh                # Desinstalador
├── Changelog.md                # Historial de versiones
├── README.md                   # Portada del proyecto
│
├── doc/                        # Documentación detallada
│   ├── installation.md
│   ├── usage-and-examples.md
│   ├── prometheus-history.md
│   ├── exporting.md
│   └── development.md
│
├── krca/                       # Paquete Python principal
│   ├── __init__.py             # API pública y resolución determinista de versión
│   ├── __main__.py             # Entry point de `krca` y `kubectl-krca`
│   ├── cli.py                  # Parser de argumentos y ayuda coloreada
│   ├── core.py                 # Orquestación paralela, filtros, ordenamiento y totales
│   ├── colorizer.py            # Reglas de colorización por umbrales y estado
│   ├── kubectl.py              # Cliente seguro de kubectl (shell=False, timeout)
│   ├── prometheus.py           # Cliente HTTP/HTTPS de Prometheus vía services/proxy
│   ├── history.py              # Estadísticos históricos (avg, p95, max, samples)
│   ├── exporter.py             # Exportación segura TXT / HTML / PDF
│   ├── utils.py                # Parsers de duraciones, CPU, memoria y escape PromQL
│   ├── styles.css              # Estilos base para HTML/PDF
│   ├── resize.css              # Estilos de redimensionamiento de columnas HTML
│   └── resize.js               # Script de redimensionamiento de columnas HTML
│
├── scripts/
│   ├── krca                    # Entry point para desarrollo
│   └── krca-wrapper.sh         # Wrapper bash para instalaciones con install.sh
│
├── tests/                      # Suite de tests unitarios (unittest, cero deps extra)
│   ├── test_utils.py
│   ├── test_colorizer.py
│   ├── test_kubectl.py
│   ├── test_prometheus_history.py
│   ├── test_exporter_cli.py
│   ├── test_installer.py
│   └── test_filters_sort.py
│
└── packaging/
    └── homebrew/               # Fórmula y guía del tap upszot/homebrew-krca
```

---

## Ejecutar KRCA en desarrollo

```bash
python3 -m krca --help
python3 -m krca --kubeconfig ~/.kube/config -n kube-system --sort-by=cpu --sum
```

---

## Ejecutar tests locales

La suite usa el módulo estándar `unittest` (no requiere instalar `pytest`, aunque también es compatible con `pytest`):

```bash
# Ejecutar toda la suite
python3 -m unittest discover -s tests -v

# Validar sintaxis de scripts shell
bash -n install.sh uninstall.sh scripts/krca-wrapper.sh
```

---

## Flujo de CI/CD (GitHub Actions)

### Validación de Pull Requests (`.github/workflows/ci.yml`)
En cada `push` y `pull_request` hacia `master`:
1. Corre los tests unitarios en matriz **Python 3.12, 3.13 y 3.14**.
2. Valida la sintaxis de `install.sh`, `uninstall.sh` y `scripts/krca-wrapper.sh`.
3. Construye `sdist` y `wheel` (`python -m build`), ejecuta `twine check`, valida que los assets web estén incluidos en el wheel y prueba la instalación en un `venv` limpio.

### Publicación automática (`.github/workflows/release.yml`)
Al aprobar y mergear un Pull Request en `master` con un número nuevo en `VERSION`:
1. Re-ejecuta los tests y construye/valida los artefactos.
2. Publica el paquete en **PyPI** mediante Trusted Publishing (OIDC).
3. Crea automáticamente el tag `v<VERSION>` y el **GitHub Release** con las notas extraídas de `Changelog.md`.
4. Consulta la API de PyPI para obtener la URL y el `sha256` reales del `sdist` y actualiza automáticamente `Formula/krca.rb` en `upszot/homebrew-krca` (requiere el secret `HOMEBREW_TAP_TOKEN`; ver detalles en [`packaging/homebrew/README.md`](../packaging/homebrew/README.md)).
