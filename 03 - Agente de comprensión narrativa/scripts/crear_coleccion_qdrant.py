"""Crea (si no existe) la colección de Qdrant Cloud usada para los chunks del libro."""
from qdrant_client import QdrantClient, models

import config


def crear() -> None:
    if not config.QDRANT_CLUSTER_ENDPOINT or not config.QDRANT_APY_KEY:
        raise RuntimeError("QDRANT_CLUSTER_ENDPOINT / QDRANT_APY_KEY no están configurados en el .env")

    cliente = QdrantClient(url=config.QDRANT_CLUSTER_ENDPOINT, api_key=config.QDRANT_APY_KEY)

    if cliente.collection_exists(config.QDRANT_COLLECTION_NAME):
        print(f"La colección '{config.QDRANT_COLLECTION_NAME}' ya existe.")
    else:
        cliente.create_collection(
            collection_name=config.QDRANT_COLLECTION_NAME,
            vectors_config=models.VectorParams(size=config.EMBEDDING_DIMENSIONS, distance=models.Distance.COSINE),
        )
        print(f"Colección '{config.QDRANT_COLLECTION_NAME}' creada (dim={config.EMBEDDING_DIMENSIONS}, distancia=coseno).")

    # Qdrant Cloud exige un índice de payload explícito para poder filtrar por un campo — sin
    # esto, buscar_similares() falla con 400 "Index required but not found". Idempotente: crear
    # un índice ya existente no falla, solo confirma el esquema.
    for campo, tipo in (
        ("book_id", models.PayloadSchemaType.KEYWORD),
        ("chapter_number", models.PayloadSchemaType.INTEGER),
        ("characters", models.PayloadSchemaType.KEYWORD),
    ):
        cliente.create_payload_index(collection_name=config.QDRANT_COLLECTION_NAME, field_name=campo, field_schema=tipo)
        print(f"Índice de payload asegurado: {campo} ({tipo.value})")


if __name__ == "__main__":
    crear()
