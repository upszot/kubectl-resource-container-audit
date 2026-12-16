# 📈 Análisis Histórico con Prometheus

Además del consumo instantáneo (`kubectl top`), KRCA consulta **Prometheus** (`kube-prometheus-stack` o **Thanos Querier** en Kubernetes/OpenShift) para calcular promedios y picos históricos de CPU y memoria por contenedor.

---

## Cómo funciona

- KRCA **autodetecta** el servicio de Prometheus en el cluster (`prometheus`, `thanos-querier` en namespaces como `monitoring`, `openshift-monitoring`, `prometheus`, `observability`).
- Detecta automáticamente si el endpoint responde por **`http:`** (p. ej. puerto `9090`) o **`https:`** (p. ej. OpenShift puerto `9091`), con fallback automático entre ambos esquemas.
- Consulta la API a través del **proxy del API server de Kubernetes** (`services/proxy`), reutilizando tu kubeconfig y permisos RBAC: **no necesita port-forward, ingress ni credenciales adicionales**.
- Ejecuta las consultas de CPU y memoria en **paralelo** y filtra automáticamente por el namespace efectivo cuando no se pasa `-A`.
- Métricas cAdvisor utilizadas:
  - `rate(container_cpu_usage_seconds_total[5m])`
  - `container_memory_working_set_bytes`

---

## Ejemplos de uso

```sh
# Histórico básico (agrega STATUS, RESTARTS, CPU_AVG/P95/MAX, MEM_AVG/P95/MAX)
kubectl krca -n monitoring --history

# Histórico con todas las columnas (incluye SAMPLES, NODE_IP y NODE)
kubectl krca -n monitoring -o wide --history

# Ordenar por pico P95 de memoria en las últimas 24h (Top 6)
kubectl krca -n monitoring --history --history-window 24h --sort-by=mem_p95 --top 6

# Combinar filtro por label + ventana de 7 días + fila TOTAL + reporte HTML
kubectl krca -n kube-system -l app.kubernetes.io/name=elastic-agent \
  --history --history-window 7d --sort-by=cpu_p95 --sum --output-file audit-7d.html

# Columnas personalizadas con métricas históricas (activa --history automáticamente)
kubectl krca -n production -o custom-columns=POD,CONTAINER,CPU_AVG,CPU_P95,MEM_P95,MEM_MAX,SAMPLES
```

![Análisis histórico con Prometheus](../.img/prometheus/krca-prometheus_01.png)

---

## Columnas históricas

| Columna | Contenido |
|---|---|
| `CPU_AVG` | Promedio de CPU en la ventana (milicores) |
| `CPU_P95` | Percentil 95 de CPU (milicores) |
| `CPU_MAX` | Pico máximo de CPU (milicores) |
| `MEM_AVG` | Promedio de memoria de trabajo (MiB) |
| `MEM_P95` | Percentil 95 de memoria de trabajo (MiB) |
| `MEM_MAX` | Pico máximo de memoria de trabajo (MiB) |
| `SAMPLES` | Cantidad de muestras usadas (incluida en `-o wide` o `custom-columns`) |

### Colores en modo histórico

- **CPU:** evalúa el uso típico con `CPU_AVG` y los picos en `CPU_P95` / `CPU_MAX`.
- **Memoria:** evalúa el uso típico en `MEM_AVG` y destaca en rojo/amarillo los picos en `MEM_P95` / `MEM_MAX` que anticipan un posible **OOMKill**.

---

## Opciones

| Opción | Descripción | Default |
|---|---|---|
| `--history` | Activa columnas históricas desde Prometheus | desactivado |
| `--history-window DUR` | Ventana de análisis (`30m`, `12h`, `7d`, `2w`) | `7d` |
| `--history-step DUR` | Paso de muestreo (`1m`, `5m`, `15m`) | `5m` |
| `--prometheus-namespace NS` | Namespace del servicio de Prometheus | autodetección |
| `--prometheus-service NAME` | Nombre del servicio (acepta `ns/nombre`) | autodetección |
| `--prometheus-timeout SEC` | Timeout de consulta en segundos | `60` |

---

## Permisos necesarios (RBAC)

El usuario necesita permiso `get` sobre el subrecurso `services/proxy` en el namespace donde corre Prometheus:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: krca-prometheus-proxy
  namespace: monitoring
rules:
  - apiGroups: [""]
    resources: ["services/proxy"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: krca-prometheus-proxy
  namespace: monitoring
subjects:
  - kind: User
    name: <su-usuario>
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: krca-prometheus-proxy
  apiGroup: rbac.authorization.k8s.io
```

---

## Notas y solución de problemas

- **Retención de Prometheus:** la ventana (`--history-window`) no puede superar la retención configurada en Prometheus (en `kube-prometheus-stack` suele ser `10d`).
- **Picos breves:** si necesitás mayor granularidad, bajá el paso con `--history-step 1m`.
- **Fallback resiliente:** si Prometheus no está disponible o faltan permisos RBAC, KRCA muestra una advertencia clara por `stderr` y continúa mostrando la tabla live (con las columnas históricas en `-`).
- **Depuración:** agregá `--debug` para ver en `stderr` el servicio descubierto, el esquema (`http://` o `https://`), la ventana, el paso y el selector PromQL exacto.
