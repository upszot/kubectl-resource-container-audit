# 📄 Exportación de Reportes (TXT, HTML y PDF)

KRCA permite guardar cualquier auditoría (live, `-o wide`, `--history`, `-l`, `--node`, `--sort-by`, `--top`, `--sum`, `--number`) en archivo usando `--output-file`.

---

## Formatos soportados

| Extensión | Características |
|---|---|
| **`.txt`** | Texto plano UTF-8. Mantiene colores ANSI por defecto o los elimina con `--no-color` / `NO_COLOR=1`. |
| **`.html`** | Tabla HTML autocontenida que conserva los colores ANSI de cada celda, escapa caracteres especiales (`<none>` visible, protección XSS) e incluye **columnas redimensionables** con el mouse (`resize.js`). |
| **`.pdf`** | Generado vía `wkhtmltopdf` en calidad de impresión (sin grips ni JS), con orientación `portrait` por defecto o `landscape` con `--landscape`. |

---

## Opciones de exportación

| Flag | Descripción |
|---|---|
| `--output-file FILE` | Ruta del archivo destino (`.txt`, `.html` o `.pdf`) |
| `--force` | Sobrescribe el archivo si ya existe (sin `--force`, devuelve error en `stderr` y código de salida `1`) |
| `--landscape` | Orientación horizontal (`A4 landscape`) para reportes PDF / impresión |
| `--no-color` | Desactiva colores tanto en `.txt` como en `.html`/`.pdf` |
| `--no-headers` | Omite los encabezados en el archivo exportado |

---

## Ejemplos

```sh
# Reporte HTML interactivo con Top 20 por memoria y totales
kubectl krca -A --sort-by=memory --top 20 --sum --number --output-file top20-memory.html

# Reporte semanal histórico en PDF horizontal sobrescribiendo si existe
kubectl krca -A -o wide --history --history-window 7d \
  --sort-by=mem_p95 --landscape --force --output-file audit-semanal.pdf

# Exportación a texto plano limpio (sin ANSI) para adjuntar a un ticket o script
kubectl krca -n production --no-color --output-file production.txt
```

---

## Requisito para PDF (`wkhtmltopdf`)

Para exportar a `.pdf` es necesario tener instalado `wkhtmltopdf`:

```bash
# Ubuntu / Debian
sudo apt install wkhtmltopdf

# RHEL / Rocky / Fedora
sudo dnf install wkhtmltopdf

# macOS (Homebrew)
brew install --cask wkhtmltopdf
```
