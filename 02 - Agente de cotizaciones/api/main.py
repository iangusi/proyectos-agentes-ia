"""Punto de entrada de la aplicación FastAPI."""
import logging

from fastapi import FastAPI

import config
from api.webhook import router as webhook_router

logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL, logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

app = FastAPI(title="Agente de cotizaciones - TechNova Solutions")
app.include_router(webhook_router)


@app.get("/")
def salud():
    return {"status": "ok"}
