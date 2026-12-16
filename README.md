<div align="center">
  <img src=".img/krca-logo3.png" alt="KRCA Logo" width="460">

  <h1>🔍 KRCA — Kubernetes Resource Container Audit</h1>

  <p>
    <a href="https://pypi.org/project/krca/"><img src="https://img.shields.io/pypi/v/krca.svg" alt="PyPI version"></a>
    <a href="https://pypi.org/project/krca/"><img src="https://img.shields.io/pypi/pyversions/krca.svg" alt="Python versions"></a>
    <a href="https://github.com/upszot/kubectl-resource-container-audit/actions/workflows/ci.yml"><img src="https://github.com/upszot/kubectl-resource-container-audit/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
    <a href="./LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0--or--later-blue.svg" alt="License"></a>
  </p>

  <p><strong>Monitor • Analyze • Optimize your Kubernetes &amp; OpenShift containers</strong></p>
</div>

> Plugin de línea de comandos para `kubectl` que audita el uso real de **CPU, memoria, requests, limits y picos históricos (Prometheus)** en contenedores de Kubernetes/OpenShift, destacando anomalías al instante mediante un sistema visual de colores.

<p align="center">
  <img src=".img/krca-demo.gif" alt="Demostración animada de KRCA" width="100%">
</p>

## ✨ Qué te permite detectar

- 🔴 **Uso crítico o por encima del `limit`** (riesgo de CPU throttling u OOMKill) y pods en `CrashLoopBackOff`
- 🟡 **Configuraciones ausentes** (`<none>`) de `requests` o `limits` y zonas de advertencia
- 🔵 **Contenedores infrautilizados** o sobredimensionados (`limit / request` desproporcionado)
- 📈 **Picos históricos (`AVG`, `P95`, `MAX`)** consultando Prometheus / Thanos Querier vía `services/proxy` sin port-forward
- 🔎 **Filtros y rankings al instante** por label (`-l`), nodo (`--node`), `--field-selector`, `--sort-by`, `--top`, `--sum` y multi-cluster (`--context` / `--kubeconfig`)

---

## 📥 Instalación rápida

| Método | Comando |
|---|---|
| **Homebrew** (macOS / Linux) | `brew install upszot/krca/krca` |
| **PyPI (`pipx`)** | `pipx install krca` |
| **Script Linux (`sudo`)** | `curl -fsSL https://raw.githubusercontent.com/upszot/kubectl-resource-container-audit/master/install.sh \| sudo bash` |

Todos los métodos dejan disponibles **`kubectl krca`** y el alias directo **`krca`**.
👉 Ver requisitos, opciones avanzadas (`--branch`, `--prefix`, `--doctor`) y desinstalación en **[doc/installation.md](doc/installation.md)**.

---

## 🚀 Inicio rápido

```sh
# Ver ayuda completa con colores y leyenda visual
kubectl krca --help

# Filtrar por label, ordenar por CPU y ver totales
kubectl krca -n kube-system -l app.kubernetes.io/name=elastic-agent --sort-by=cpu --sum

# Top 15 contenedores con mayor consumo de CPU en todo el cluster
kubectl krca -A --sort-by=cpu --top 15 --sum

# Auditar un nodo específico ordenado por memoria
kubectl krca -A --node worker-01 --sort-by=memory --sum

# Análisis histórico de 24h con Prometheus ordenado por P95 de memoria
kubectl krca -n monitoring --history --history-window 24h --sort-by=mem_p95 --top 6

# Exportar reporte interactivo a HTML o PDF horizontal
kubectl krca -A --sort-by=memory --top 20 --sum --output-file audit.html
```

<p align="center">
  <img src=".img/krca--help.png" alt="Salida de kubectl krca --help" width="90%">
</p>

---

## 📚 Documentación

| Guía | Contenido |
|---|---|
| **[📥 Instalación y Mantenimiento](doc/installation.md)** | Homebrew, PyPI, `install.sh` (servidores endurecidos `umask 0077`), `--doctor` y desinstalación |
| **[🔎 Guía de Uso y Ejemplos](doc/usage-and-examples.md)** | Filtros (`-l`, `--node`, `--field-selector`), `--sort-by`/`--asc`, `--top`, `--sum`, multi-cluster, `custom-columns` y umbrales |
| **[📈 Análisis Histórico (Prometheus)](doc/prometheus-history.md)** | Autodetección HTTP/HTTPS (Kubernetes/OpenShift/Thanos), columnas `AVG/P95/MAX`, permisos RBAC y troubleshooting |
| **[📄 Exportación de Reportes](doc/exporting.md)** | Reportes `.txt`, `.html` interactivo (columnas redimensionables) y `.pdf` con `wkhtmltopdf` |
| **[🛠️ Desarrollo, Tests y CI/CD](doc/development.md)** | Estructura del proyecto, tests locales (`unittest`), workflows de CI y publicación automática en PyPI/Homebrew |
| **[📝 Changelog](Changelog.md)** | Historial completo de versiones (fuente única de versión en [`VERSION`](VERSION)) |

---

## 🎨 Sistema de colores

| Color | Significado |
|---|---|
| 🟢 **Verde** | Uso normal entre `request` y `limit`. Estado: `Running`. |
| 🟡 **Amarillo** | Uso `> warning-pct`. `requests` o `limits` sin definir (`<none>`). Estado: `Terminated: Completed`. |
| 🔴 **Rojo** | Uso `> danger-pct` o uso `> limit`. Estado: `CrashLoopBackOff`. |
| 🟣 **Púrpura** | Uso `< request` o diferencia excesiva `limit / request > diff-pct`. |
| 🔵 **Azul** | Infrautilización severa (`< underuse-pct`). Otros estados (`Pending`, `Waiting`, etc.). |

<p align="center">
  <img src=".img/krca-example.png" alt="Ejemplo de salida coloreada de KRCA" width="95%">
</p>

---

## 🧑‍💻 Autor y Colaboradores

- **Desarrollado por:** [@upszot](https://github.com/upszot) para entornos Kubernetes y OpenShift.
- **Colaboradores:** **@Miguel** (2do tester :-D) y [RockD](https://github.com/RockD).

## 📄 Licencia

Distribuido bajo licencia **[GPL-3.0-or-later](./LICENSE)**.
