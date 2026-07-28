"""Aplica storage/schema.sql al Supabase real vía conexión directa a Postgres (psycopg2).

No usa la API REST (PostgREST) porque no permite DDL. Todo el schema.sql es
`CREATE ... IF NOT EXISTS`, así que este script es idempotente: se puede re-ejecutar sin romper
nada si ya corrió antes.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import psycopg2  # noqa: E402

import config  # noqa: E402
from domain import tablas  # noqa: E402


def aplicar() -> None:
    if not config.SUPABASE_DB_URL:
        raise RuntimeError("SUPABASE_DB_URL no está configurado en el .env")

    ruta_schema = config.BASE_DIR / "storage" / "schema.sql"
    sql = ruta_schema.read_text(encoding="utf-8")

    conn = psycopg2.connect(config.SUPABASE_DB_URL, connect_timeout=15)
    try:
        with conn.cursor() as cur:
            cur.execute(sql)
        conn.commit()
        print(f"Schema aplicado desde {ruta_schema}")

        with conn.cursor() as cur:
            for tabla in tablas.TODAS:
                cur.execute(f'SELECT count(*) FROM "{tabla}"')
                print(f"  {tabla}: {cur.fetchone()[0]} filas")
    finally:
        conn.close()


if __name__ == "__main__":
    aplicar()
