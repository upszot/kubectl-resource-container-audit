# 📥 Instalación y Mantenimiento

KRCA instala dos comandos equivalentes: **`krca`** (alias directo) y **`kubectl-krca`** (plugin de `kubectl`, invocable como `kubectl krca`).

---

## Requisitos

- **Python 3.12+**
- **`kubectl`** configurado con acceso a un cluster Kubernetes/OpenShift
- Permisos RBAC para listar pods (`kubectl get pods -o json`)
- **[metrics-server](https://github.com/kubernetes-sigs/metrics-server)** desplegado en el cluster (para métricas live `kubectl top`)
- *(Opcional)* **Prometheus / kube-prometheus-stack / Thanos Querier** para el análisis histórico (`--history`)
- *(Opcional)* **`wkhtmltopdf`** únicamente para exportar reportes en `.pdf`

---

## Opción 1: Homebrew (macOS / Linux)

```bash
brew install upszot/krca/krca
```

Para actualizar a la última versión publicada:

```bash
brew update && brew upgrade krca
```

> KRCA depende únicamente de `tabulate` (la comunicación con Kubernetes se realiza mediante el binario `kubectl`), por lo que la instalación es liviana y no requiere librerías nativas adicionales.

---

## Opción 2: PyPI (`pipx` / `pip`)

```bash
# Recomendado: entorno aislado con pipx
pipx install krca

# Para actualizar con pipx
pipx upgrade krca
```

O dentro de un virtualenv propio:

```bash
python3 -m venv ~/.venvs/krca && source ~/.venvs/krca/bin/activate
pip install --upgrade krca
```

---

## Opción 3: Instalador `install.sh` (Linux con `sudo`)

Instalación rápida de la rama estable (`master`):

```bash
curl -fsSL https://raw.githubusercontent.com/upszot/kubectl-resource-container-audit/master/install.sh | sudo bash
```

El instalador (`v7.3`):

- Descarga el código en un solo archivo comprimido.
- Crea un **venv aislado** dentro de `/usr/local/share/kubectl-resource-container-audit/venv` e instala únicamente `tabulate`, sin tocar los paquetes Python del sistema.
- Fija `umask 022` y normaliza permisos bajo principio de mínimo privilegio (`755` en directorios y scripts ejecutables, `644` en archivos de código/datos y `a+rX` en `venv/`), por lo que funciona sin problemas en servidores endurecidos con `umask 0077`/`0027`.
- Lee la versión desde [`VERSION`](../VERSION), purga paquetes `krca` residuales del venv y verifica la ejecución tanto como `root` como bajo `$SUDO_USER`.
- Es idempotente: volver a ejecutarlo actualiza la instalación conservando el `venv`.

### Opciones del instalador

```bash
# Instalar una rama, tag o commit específico (ej. v6.2.1)
curl -fsSL https://raw.githubusercontent.com/upszot/kubectl-resource-container-audit/v6.2.1/install.sh \
  | sudo bash -s -- --branch v6.2.1

# Instalar desde un checkout local (sin red)
sudo ./install.sh --source .

# Directorios personalizados (no requiere sudo si los directorios son escribibles)
./install.sh --prefix "$HOME/.local/share/krca" --bin-dir "$HOME/.local/bin"

# Ver todas las opciones
./install.sh --help
```

---

## Diagnóstico de instalación (`--doctor`)

Si `kubectl krca --version` reporta una versión distinta a la esperada o un usuario no-root tiene problemas de permisos, ejecutá:

```bash
./install.sh --doctor
# o con un prefix personalizado:
./install.sh --doctor --prefix /usr/local/share/kubectl-resource-container-audit
```

`--doctor` verifica:
- Consistencia entre `VERSION`, el módulo importado por Python y la salida de `kubectl-krca --version`.
- Si existe otro binario `kubectl-krca` (pipx, Homebrew, instalación vieja) con prioridad en el `PATH`.
- Si hay paquetes `krca` residuales dentro del `venv`.
- Permisos de lectura y travesía para usuarios no-root en `$INSTALL_DIR`, `VERSION`, `scripts/krca-wrapper.sh` y `venv/`.

---

## Desinstalación

Con `uninstall.sh`:

```bash
curl -fsSL https://raw.githubusercontent.com/upszot/kubectl-resource-container-audit/master/uninstall.sh | sudo bash -s -- --yes
```

O desde un checkout local (también disponible como `sudo ./install.sh --uninstall --yes`):

```bash
sudo ./uninstall.sh --yes
```
