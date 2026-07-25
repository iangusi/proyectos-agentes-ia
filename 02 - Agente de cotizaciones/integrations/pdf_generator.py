"""Generación local del PDF de una cotización con reportlab (sin red, sin credenciales)."""
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

import config

_ENCABEZADO_DETALLE = ["Concepto", "Cantidad", "Precio unitario", "Subtotal"]


def _fmt_moneda(valor) -> str:
    try:
        return f"${float(valor):,.2f} MXN"
    except (TypeError, ValueError):
        return "$0.00 MXN"


def generar_pdf_cotizacion(cotizacion: dict, detalle: list[dict], cliente: dict) -> Path:
    """Genera el PDF en config.PDF_OUTPUT_DIR y devuelve su ruta local. Funciona con `detalle`
    vacío o con campos opcionales ausentes en `cotizacion`/`cliente`."""
    config.PDF_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    id_cotizacion = cotizacion.get("id_cotizacion", "SIN-ID")
    ruta = config.PDF_OUTPUT_DIR / f"{id_cotizacion}.pdf"

    estilos = getSampleStyleSheet()
    elementos = [
        Paragraph("TechNova Solutions — Cotización", estilos["Title"]),
        Paragraph(f"Cotización: {id_cotizacion}", estilos["Normal"]),
        Paragraph(f"Cliente: {cliente.get('nombre') or cliente.get('telefono', 'N/D')}", estilos["Normal"]),
        Paragraph(f"Fecha: {cotizacion.get('fecha_creacion', 'N/D')}", estilos["Normal"]),
        Paragraph(f"Vigencia: {cotizacion.get('vigencia', 'N/D')}", estilos["Normal"]),
        Spacer(1, 0.5 * cm),
    ]

    filas = [_ENCABEZADO_DETALLE]
    if detalle:
        for item in detalle:
            filas.append([
                item.get("descripcion", ""),
                str(item.get("cantidad", "")),
                _fmt_moneda(item.get("precio_unitario", 0)),
                _fmt_moneda(item.get("subtotal", 0)),
            ])
    else:
        filas.append(["(sin conceptos agregados)", "", "", ""])

    tabla = Table(filas, colWidths=[8 * cm, 2 * cm, 3.5 * cm, 3.5 * cm])
    tabla.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
    ]))
    elementos.append(tabla)
    elementos.append(Spacer(1, 0.5 * cm))

    elementos.append(Paragraph(f"Subtotal productos/servicios: {_fmt_moneda(cotizacion.get('costo_prod_serv', 0))}", estilos["Normal"]))
    if cotizacion.get("tipo_entrega") == "a_direccion":
        elementos.append(Paragraph(f"Dirección de entrega: {cotizacion.get('direccion_entrega', 'N/D')}", estilos["Normal"]))
        elementos.append(Paragraph(f"Costo de entrega: {_fmt_moneda(cotizacion.get('costo_entrega', 0))}", estilos["Normal"]))
    if cotizacion.get("descuento"):
        elementos.append(Paragraph(f"Descuento: {_fmt_moneda(cotizacion.get('descuento', 0))}", estilos["Normal"]))
    elementos.append(Paragraph(f"<b>Total: {_fmt_moneda(cotizacion.get('total', 0))}</b>", estilos["Normal"]))
    elementos.append(Spacer(1, 0.5 * cm))
    elementos.append(Paragraph(
        "Esta cotización es únicamente una propuesta y no representa un pedido confirmado. "
        "Vigencia de 7 días naturales a partir de la fecha de creación.",
        estilos["Italic"],
    ))

    documento = SimpleDocTemplate(str(ruta), pagesize=letter)
    documento.build(elementos)
    return ruta
