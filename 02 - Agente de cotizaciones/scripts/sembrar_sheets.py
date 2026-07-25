"""Crea las 11 pestañas del Google Sheet real (con encabezados) e inserta los datos de ejemplo
de `documentación y planeación/` (productos.json, servicios.json, Información del negocio.json).

Uso:
    python -m scripts.sembrar_sheets

Requiere GOOGLE_SHEETS_ID y GOOGLE_SHEETS_CREDENTIALS_PATH configurados en .env, con la cuenta de
servicio ya invitada como editora del Google Sheet. Es idempotente: puede volver a ejecutarse sin
duplicar filas ya sembradas (se identifica por id, o por nombre en el caso de Servicios).
"""
import json
import sys

import config
from domain import tablas
from storage.sheets_repo import SheetsRepositorio


def _asegurar_pestanas(repo: SheetsRepositorio) -> None:
    for tabla in tablas.TODAS:
        repo.listar(tabla)  # fuerza la creación de la pestaña con encabezados si no existe
        print(f"  Pestaña OK: {tabla}")


def _sembrar_desde_json(repo: SheetsRepositorio, tabla: str, archivo: str, campo_id: str) -> None:
    ruta = config.SEED_DIR / archivo
    if not ruta.exists():
        print(f"  [omitido] No se encontró {ruta}")
        return
    with open(ruta, "r", encoding="utf-8") as f:
        registros = json.load(f)
    existentes = {r.get(campo_id) for r in repo.listar(tabla)}
    insertados = 0
    for registro in registros:
        valor_id = registro.get(campo_id)
        if valor_id and valor_id in existentes:
            continue
        repo.insertar(tabla, campo_id, registro)
        insertados += 1
    print(f"  {tabla}: {insertados} fila(s) nueva(s) insertada(s) de {len(registros)} en {archivo}.")


def _sembrar_servicios(repo: SheetsRepositorio) -> None:
    ruta = config.SEED_DIR / "servicios.json"
    if not ruta.exists():
        print(f"  [omitido] No se encontró {ruta}")
        return
    with open(ruta, "r", encoding="utf-8") as f:
        registros = json.load(f)
    existentes = {s["nombre"] for s in repo.listar(tablas.SERVICIOS)}
    insertados = 0
    for registro in registros:
        if registro["nombre"] in existentes:
            continue
        repo.insertar(tablas.SERVICIOS, "id_servicio", registro)
        insertados += 1
    print(f"  {tablas.SERVICIOS}: {insertados} fila(s) nueva(s) insertada(s) de {len(registros)} en servicios.json.")


def main() -> None:
    if not config.GOOGLE_SHEETS_ID:
        print("Falta GOOGLE_SHEETS_ID en el archivo .env. Configúralo antes de sembrar el Sheet real.")
        sys.exit(1)

    repo = SheetsRepositorio(config.GOOGLE_SHEETS_ID, config.GOOGLE_SHEETS_CREDENTIALS_PATH)

    print("Creando/verificando pestañas...")
    _asegurar_pestanas(repo)

    print("Sembrando datos de ejemplo...")
    _sembrar_desde_json(repo, tablas.PRODUCTOS, "productos.json", "id_producto")
    _sembrar_desde_json(repo, tablas.INFORMACION_NEGOCIO, "Información del negocio.json", "id_informacion")
    _sembrar_servicios(repo)

    print("Listo.")


if __name__ == "__main__":
    main()
