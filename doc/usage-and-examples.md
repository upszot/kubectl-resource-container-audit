# 🔎 Guía de Uso y Ejemplos

Esta guía reúne los casos de uso más frecuentes de KRCA, sus filtros, ordenamiento, totales, multi-cluster y el sistema de colores.

---

## Uso básico

```sh
# Auditar el namespace activo del contexto
kubectl krca

# Auditar un namespace específico
kubectl krca -n kube-system

# Auditar todos los namespaces con información extendida (STATUS, RESTARTS, NODE_IP, NODE)
kubectl krca -A -o wide

# Mostrar números de fila
kubectl krca -n production --number
```

---

## Filtros, ordenamiento y totales

| Opción | Descripción |
|---|---|
| `-l`, `--selector EXPR` | Filtra pods y métricas por label selector (`k=v`, `k in (a,b)`, `!k`) |
| `--node NODE` | Filtra contenedores corriendo en un nodo específico (`spec.nodeName=<NODE>`) |
| `--field-selector EXPR` | Filtro nativo de campos de `kubectl get pods` (ej. `status.phase=Running`) |
| `--sort-by COLUMN` | Ordena por valor numérico real (descendente por defecto; ej. `cpu`, `memory`/`mem`, `req_cpu`, `restarts`, `mem_p95`) |
| `--asc` | Invierte `--sort-by` a orden ascendente (menor a mayor) |
| `--top N` | Limita la salida a las primeras `N` filas tras ordenar (preservando headers y HTML/PDF) |
| `--sum` | Agrega una fila `TOTAL (N)` al final con la suma numérica de recursos de las filas mostradas |
| `--no-headers` | Omite la fila de encabezados (ideal para scripts y pipes) |

### Ejemplos prácticos

#### 1. Filtrar por label + ordenar por CPU + totales (`--sum`)

```sh
kubectl krca -n kube-system -l app.kubernetes.io/name=elastic-agent --sort-by=cpu --sum
```

![Ejemplo live con filtros, ordenamiento y totales](../.img/krca-example.png)

#### 2. Top N consumidores del cluster

```sh
# Top 15 contenedores por CPU en todo el cluster
kubectl krca -A --sort-by=cpu --top 15 --sum

# Top 20 contenedores por memoria (alias 'mem' o 'memory')
kubectl krca -A --sort-by=mem --top 20 --sum

# Los 10 contenedores con menor consumo de CPU (orden ascendente)
kubectl krca -A --sort-by=cpu --asc --top 10
```

#### 3. Auditar un nodo específico (`--node`)

```sh
# Todos los contenedores de worker-01 ordenados por memoria con suma total
kubectl krca -A --node worker-01 --sort-by=memory --sum

# Combinado con --field-selector (sólo pods Running en ese nodo)
kubectl krca -A --node worker-01 --field-selector status.phase=Running --sort-by=cpu
```

#### 4. Detectar pods con reinicios

```sh
kubectl krca -A -o wide --field-selector status.phase=Running --sort-by=restarts --top 10
```

---

## Multi-cluster (`--context` y `--kubeconfig`)

Podés auditar otros clusters sin modificar tu contexto actual (`kubectl config use-context`). Ambos flags se propagan automáticamente a todas las llamadas de `kubectl` y también a Prometheus en modo `--history`:

```sh
# Usar otro contexto del kubeconfig actual
kubectl krca --context prod-east -A --sort-by=cpu --top 15 --sum

# Usar un archivo kubeconfig dedicado
kubectl krca --kubeconfig ~/.kube/staging.yaml -n monitoring --history --sort-by=mem_p95
```

---

## Columnas personalizadas (`-o custom-columns`)

```sh
kubectl krca -n production -o custom-columns=POD,CONTAINER,CPU,REQ_CPU,LIM_CPU,MEMORY,LIM_MEM --sort-by=memory
```

**Columnas disponibles:**
- **Live:** `NAMESPACE`, `POD`, `CONTAINER`, `CPU`, `REQ_CPU`, `LIM_CPU`, `MEMORY`, `REQ_MEM`, `LIM_MEM`, `STATUS`, `RESTARTS`, `NODE_IP`, `NODE`
- **Históricas (Prometheus):** `CPU_AVG`, `CPU_P95`, `CPU_MAX`, `MEM_AVG`, `MEM_P95`, `MEM_MAX`, `SAMPLES`

*(Si incluís alguna columna histórica en `-o custom-columns` o en `--sort-by`, KRCA activa `--history` automáticamente).*

---

## Sistema de colores y umbrales

| Color | Significado |
|---|---|
| 🟢 **Verde** | Uso normal entre `request` y `limit` (por debajo de `warning-pct`). Estado `Running`. |
| 🟡 **Amarillo** | Uso `> warning-pct` del `limit`. `requests` o `limits` sin definir (`<none>`). Estado `Terminated: Completed`. Reinicios `1–4`. |
| 🔴 **Rojo** | Uso `> danger-pct` del `limit` o uso por encima del `limit`. Estado `Waiting: CrashLoopBackOff`. Reinicios `>= 5`. |
| 🟣 **Púrpura** | Uso por debajo del `request` o relación `limit / request > diff-pct`. |
| 🔵 **Azul** | Infrautilización severa (`< underuse-pct` del `request`). Otros estados (`Pending`, `Waiting`, etc.). |

### Umbrales configurables

| Flag | Descripción | Default |
|---|---|---|
| `--warning-pct PCT` | Porcentaje del límite para alerta amarilla | `60%` |
| `--danger-pct PCT` | Porcentaje del límite para alerta roja | `75%` |
| `--diff-pct PCT` | Relación `limit / request` para marcar púrpura | `300%` |
| `--underuse-pct PCT` | Porcentaje mínimo del `request` antes de marcar azul | `5%` |

```sh
# Auditoría más estricta: warning desde 50%, danger desde 70%, infrautilización < 10%
kubectl krca -A --warning-pct 50 --danger-pct 70 --underuse-pct 10 --sort-by=memory --top 20
```

> **Colores en pipes y scripts:** los colores ANSI se mantienen activos incluso con `|` (para que `kubectl krca -A | grep app` siga mostrándose con colores). Para salida limpia sin ANSI, usá `--no-color` o la variable de entorno `NO_COLOR=1`.
