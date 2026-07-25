import config
from integrations import pdf_generator


def test_genera_pdf_con_datos_completos(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "PDF_OUTPUT_DIR", tmp_path)
    cotizacion = {
        "id_cotizacion": "COT-0001", "fecha_creacion": "24/07/2026", "vigencia": "31/07/2026",
        "costo_prod_serv": 16499.0, "tipo_entrega": "a_direccion", "direccion_entrega": "Calle 123",
        "costo_entrega": 130.0, "descuento": 0.0, "total": 16629.0,
    }
    detalle = [{"descripcion": "Laptop Ultrabook TechNova Pro 14", "cantidad": 1, "precio_unitario": 16499.0, "subtotal": 16499.0}]
    cliente = {"nombre": "Ana Pérez", "telefono": "5215500000000"}

    ruta = pdf_generator.generar_pdf_cotizacion(cotizacion, detalle, cliente)

    assert ruta.exists()
    assert ruta.name == "COT-0001.pdf"
    assert ruta.stat().st_size > 0


def test_genera_pdf_con_detalle_vacio_y_campos_ausentes(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "PDF_OUTPUT_DIR", tmp_path)
    ruta = pdf_generator.generar_pdf_cotizacion({"id_cotizacion": "COT-0002"}, [], {})
    assert ruta.exists()
    assert ruta.stat().st_size > 0
