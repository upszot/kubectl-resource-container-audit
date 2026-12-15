# Homebrew

KRCA se distribuye a través de un **tap propio**:

```bash
brew install upszot/krca/krca
```

El tap es el repositorio `upszot/homebrew-krca`, que contiene
`Formula/krca.rb`.

## Por qué un tap y no `homebrew-core`

`homebrew-core` exige notabilidad (estrellas/forks/watchers). Mientras KRCA no
alcance esos umbrales, la vía correcta es un tap de terceros. Cuando el proyecto
crezca se puede proponer la fórmula a `homebrew-core`.

## Publicar una nueva versión

### Forma automática (recomendada — GitHub Actions)

Al mergear un Pull Request a `master` con un número nuevo en [`VERSION`](../../VERSION),
el workflow `.github/workflows/release.yml` ejecuta todo automáticamente:

1. Corre los tests y construye `sdist`/`wheel`.
2. Publica el paquete en **PyPI** (mediante Trusted Publishing).
3. Crea el tag `v<VERSION>` y el **GitHub Release** con las notas del `Changelog.md`.
4. Consulta la API de PyPI para obtener la URL y el `sha256` reales del `sdist` y
   actualiza `Formula/krca.rb` en `upszot/homebrew-krca`.

#### Configuración única requerida

1. **PyPI Trusted Publishing**:
   - En [pypi.org](https://pypi.org/manage/account/publishing/) (o *Manage → Publishing* del proyecto `krca`), agregá un publisher de GitHub Actions con:
     - Owner: `upszot`
     - Repository: `kubectl-resource-container-audit`
     - Workflow name: `release.yml`
     - Environment name: `pypi`
   - En GitHub (*Settings → Environments*), asegurá que exista el environment llamado `pypi`.
2. **Secret `HOMEBREW_TAP_TOKEN` (para push a `upszot/homebrew-krca`)**:
   - En GitHub (*Settings → Developer settings → Personal access tokens → Fine-grained tokens*), generá un token con:
     - **Repository access**: *Only select repositories* → `upszot/homebrew-krca`
     - **Repository permissions**: `Contents` → *Read and write*
   - En `upszot/kubectl-resource-container-audit` (*Settings → Secrets and variables → Actions → New repository secret*), creá el secret llamado **`HOMEBREW_TAP_TOKEN`** con ese valor.

### Forma manual (fallback)

1. Publicar el `sdist` en PyPI (el workflow de release lo hace al mergear a `master` o crear un tag).
2. Obtener la URL y el `sha256` del `sdist`:

   ```bash
   curl -s https://pypi.org/pypi/krca/json \
     | jq -r '.urls[] | select(.packagetype=="sdist") | "\(.url)\n\(.digests.sha256)"'
   ```

3. Actualizar `url`, `sha256` y `version` implícita en la fórmula del tap:

   ```bash
   cd homebrew-krca
   brew bump-formula-pr --strict krca --url <url> --sha256 <sha256>
   # o editar Formula/krca.rb y luego:
   brew update-python-resources Formula/krca.rb
   ```

4. Validar:

   ```bash
   brew audit --strict --online krca
   brew style Formula/krca.rb
   brew install --build-from-source ./Formula/krca.rb
   brew test krca
   ```

5. Commit y push al repo del tap.

> **Nota sobre dependencias**: KRCA sólo depende de `tabulate` (la interacción
> con Kubernetes se realiza mediante el binario `kubectl`), por lo que la
> fórmula no requiere dependencias nativas adicionales.

## Crear el tap por primera vez

```bash
# En GitHub: crear el repo upszot/homebrew-krca (público, vacío)
git clone https://github.com/upszot/homebrew-krca.git
mkdir -p homebrew-krca/Formula
cp packaging/homebrew/Formula/krca.rb homebrew-krca/Formula/krca.rb
cd homebrew-krca
brew update-python-resources Formula/krca.rb
git add Formula/krca.rb
git commit -m "krca 6.0"
git push
```

Una vez publicado el tap:

```bash
brew tap upszot/krca
brew install krca
```
