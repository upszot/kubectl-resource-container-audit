#!/usr/bin/env python3
# krca/exporter.py - Módulo para exportación de resultados

import html
import os
import re
import subprocess
import tempfile
from typing import List, Optional, Sequence

from .colorizer import ResourceColorizer

_ANSI_TOKEN_RE = re.compile(r'(\x1b\[[0-9;]*m)')

_ANSI_TO_CSS = {
    '\033[1m': 'font-weight: bold;',
    '\033[30m': 'color: #000000;',  # Negro
    '\033[31m': 'color: #cc0000;',  # Rojo
    '\033[32m': 'color: #00cc00;',  # Verde
    '\033[33m': 'color: #cccc00;',  # Amarillo
    '\033[34m': 'color: #0000cc;',  # Azul
    '\033[35m': 'color: #cc00cc;',  # Magenta
    '\033[36m': 'color: #00cccc;',  # Cian
    '\033[37m': 'color: #000000;',  # Originalmente blanco, negro para contraste en fondo claro
    '\033[90m': 'color: #555555;',  # Gris oscuro
}


class Exporter:
    """Clase para manejar la exportación de resultados"""

    @staticmethod
    def _ansi_to_html(cell: str) -> str:
        """
        Convierte una celda con códigos ANSI a HTML seguro y bien formado.

        Escapa caracteres HTML (<, >, &, ") para evitar pérdida de valores como
        `<none>` y prevenir XSS, y balancea todos los `<span>` abiertos.
        """
        text = str(cell)
        parts = _ANSI_TOKEN_RE.split(text)
        output: List[str] = []
        open_spans = 0

        for part in parts:
            if not part:
                continue
            if part == '\033[0m':
                if open_spans:
                    output.append('</span>' * open_spans)
                    open_spans = 0
            elif part in _ANSI_TO_CSS:
                output.append(f'<span style="{_ANSI_TO_CSS[part]}">')
                open_spans += 1
            elif _ANSI_TOKEN_RE.fullmatch(part):
                # Otros códigos ANSI no mapeados se omiten para no contaminar el HTML
                continue
            else:
                output.append(html.escape(part))

        if open_spans:
            output.append('</span>' * open_spans)

        return ''.join(output)

    @staticmethod
    def export(
        data: str,
        output_file: Optional[str] = None,
        use_color: bool = True,
        force: bool = False,
        landscape: bool = False,
        headers: Optional[Sequence[str]] = None,
        rows: Optional[Sequence[Sequence[str]]] = None,
        show_index: bool = False,
        include_headers: bool = True,
        has_summary_row: bool = False,
    ) -> None:
        """
        Exporta los datos al formato especificado o imprime en pantalla.

        Args:
            data: Texto tabulado (usado para .txt, stdout o fallback)
            output_file: Ruta del archivo de salida (None para imprimir)
            use_color: Mantener códigos de color ANSI
            force: Sobrescribir archivo existente
            landscape: Orientación horizontal para PDF
            headers: Encabezados estructurados (opcional, preferido para HTML/PDF)
            rows: Filas estructuradas (opcional, preferido para HTML/PDF)
            show_index: Incluir columna de índice (#) en la tabla exportada
            include_headers: Incluir fila de encabezados en HTML/PDF
            has_summary_row: Si True, la última fila es TOTAL (sin número de índice)
        """
        if not output_file:
            print(data)
            return

        if os.path.exists(output_file) and not force:
            raise FileExistsError(
                f"El archivo {output_file} ya existe. Use --force para sobrescribir."
            )

        if output_file.endswith('.txt'):
            Exporter._export_text(data, output_file, use_color)
        elif output_file.endswith('.html'):
            Exporter._export_html(
                data,
                output_file,
                landscape,
                headers=headers,
                rows=rows,
                show_index=show_index,
                include_headers=include_headers,
                has_summary_row=has_summary_row,
            )
        elif output_file.endswith('.pdf'):
            Exporter._export_pdf(
                data,
                output_file,
                landscape,
                headers=headers,
                rows=rows,
                show_index=show_index,
                include_headers=include_headers,
                has_summary_row=has_summary_row,
            )
            success_msg = f"PDF generado: {output_file}"
            print(ResourceColorizer.green(success_msg) if use_color else success_msg)
        else:
            raise ValueError(
                f"Formato no soportado: {output_file} (use .txt, .html o .pdf)"
            )

    @staticmethod
    def _export_text(data: str, output_file: str, use_color: bool) -> None:
        """Exporta a archivo de texto plano"""
        content = ResourceColorizer.strip_colors(data) if not use_color else data
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(content)

    @staticmethod
    def _parse_plain_table(data: str) -> tuple[List[str], List[List[str]]]:
        """Fallback: parsea texto tabulado cuando no se pasan headers/rows."""
        lines = [line for line in data.splitlines() if line.strip()]
        if not lines:
            raise ValueError("No hay datos para exportar")

        separator = '\t' if '\t' in lines[0] else '  '
        headers = [h.strip() for h in lines[0].split(separator) if h.strip()]
        rows: List[List[str]] = []
        for line in lines[1:]:
            row = [cell.strip() for cell in line.split(separator) if cell.strip()]
            if len(row) < len(headers):
                row.extend([''] * (len(headers) - len(row)))
            rows.append(row)
        return headers, rows

    @staticmethod
    def _export_html(
        data: str,
        output_file: str,
        landscape: bool,
        resizable_columns: bool = True,
        headers: Optional[Sequence[str]] = None,
        rows: Optional[Sequence[Sequence[str]]] = None,
        show_index: bool = False,
        include_headers: bool = True,
        has_summary_row: bool = False,
    ) -> None:
        """Exporta a archivo HTML conservando los colores ANSI de forma segura."""
        if headers is not None and rows is not None:
            table_headers = [str(h) for h in headers]
            table_rows = [[str(cell) for cell in row] for row in rows]
            if show_index:
                table_headers = ["#"] + table_headers
                last_idx = len(table_rows) - 1
                table_rows = [
                    ([""] if (has_summary_row and idx == last_idx) else [str(idx)]) + row
                    for idx, row in enumerate(table_rows)
                ]
        else:
            table_headers, table_rows = Exporter._parse_plain_table(data)

        thead = (
            "<thead><tr>"
            + "".join(f"<th>{Exporter._ansi_to_html(h)}</th>" for h in table_headers)
            + "</tr></thead>"
            if include_headers
            else ""
        )
        tbody = (
            "<tbody>"
            + "".join(
                "<tr>"
                + "".join(f"<td>{Exporter._ansi_to_html(cell)}</td>" for cell in row)
                + "</tr>"
                for row in table_rows
            )
            + "</tbody>"
        )

        # Cargar estilos base
        assets_dir = os.path.dirname(__file__)
        with open(os.path.join(assets_dir, 'styles.css'), 'r', encoding='utf-8') as f:
            table_style = f.read()

        # Orientación de página dinámica según --landscape
        orientation = "landscape" if landscape else "portrait"
        table_style += f"\n@page {{\n    size: A4 {orientation};\n    margin: 10mm;\n}}\n"

        # Cargar estilos y script de redimensionamiento si está habilitado
        resize_script = ""
        if resizable_columns:
            with open(os.path.join(assets_dir, 'resize.css'), 'r', encoding='utf-8') as f:
                table_style += "\n" + f.read()
            with open(os.path.join(assets_dir, 'resize.js'), 'r', encoding='utf-8') as f:
                resize_script = f"<script>{f.read()}</script>"

        table_class = ' class="resizable"' if resizable_columns else ''
        full_html = f"""<!DOCTYPE html>
<html>
    <head>
        <meta charset="UTF-8">
        <title>Kubernetes Resource Audit</title>
        <style>{table_style}</style>
    </head>
    <body>
        <div class="container">
            <table{table_class}>
                {thead}
                {tbody}
            </table>
        </div>
        {resize_script}
    </body>
</html>
"""

        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(full_html)

    @staticmethod
    def _export_pdf(
        data: str,
        output_file: str,
        landscape: bool,
        headers: Optional[Sequence[str]] = None,
        rows: Optional[Sequence[Sequence[str]]] = None,
        show_index: bool = False,
        include_headers: bool = True,
        has_summary_row: bool = False,
    ) -> None:
        """Exporta a archivo PDF usando wkhtmltopdf"""
        with tempfile.NamedTemporaryFile(suffix='.html', delete=False) as tmp_html:
            tmp_path = tmp_html.name

        try:
            # En PDF desactivamos los grips/JS de redimensionamiento
            Exporter._export_html(
                data,
                tmp_path,
                landscape,
                resizable_columns=False,
                headers=headers,
                rows=rows,
                show_index=show_index,
                include_headers=include_headers,
                has_summary_row=has_summary_row,
            )

            options = [
                "--quiet",
                "--enable-local-file-access",
                "--print-media-type",
                "--margin-top", "10mm",
                "--margin-right", "10mm",
                "--margin-bottom", "10mm",
                "--margin-left", "10mm",
                "--encoding", "UTF-8",
                "--disable-smart-shrinking",
            ]

            if landscape:
                options.extend(["--orientation", "Landscape"])

            subprocess.run(
                ["wkhtmltopdf"] + options + [tmp_path, output_file],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )

        except subprocess.CalledProcessError as e:
            detail = e.stderr.decode('utf-8', errors='replace') if e.stderr else str(e)
            error_msg = (
                "Error al generar PDF. Verifique que:\n"
                "1. wkhtmltopdf esté instalado (sudo apt install wkhtmltopdf)\n"
                "2. La versión sea compatible (pruebe con wkhtmltopdf 0.12.6)\n"
                f"Error detallado: {detail}"
            )
            raise RuntimeError(error_msg)
        except FileNotFoundError:
            raise RuntimeError(
                "wkhtmltopdf no encontrado. Por favor instálelo:\n"
                "Ubuntu/Debian: sudo apt install wkhtmltopdf\n"
                "CentOS/RHEL: sudo yum install wkhtmltopdf"
            )
        finally:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
