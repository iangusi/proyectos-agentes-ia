"""Punto de entrada de la aplicación FastAPI."""
from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

import config
from api.chat import router as chat_router
from api.libros import router as libros_router
from api.personajes import router as personajes_router
from api.progreso import router as progreso_router
from api.timeline import router as timeline_router
from integrations.errores import ErrorConexionExterna
from services import libros_service
from storage import obtener_repositorio

logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL, logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Al arrancar, cualquier libro que haya quedado en un estado no-terminal es huérfano: su
    BackgroundTask murió con el proceso anterior y nada puede seguir corriéndolo — se marca
    'error' para que el botón "Reintentar" lo recupere."""
    try:
        huerfanos = libros_service.marcar_libros_huerfanos_como_error(obtener_repositorio())
        if huerfanos:
            logger.warning("Recuperación al arrancar: %d libro(s) marcados error: %s", len(huerfanos), huerfanos)
    except Exception:
        logger.exception("No se pudo ejecutar la recuperación de libros huérfanos al arrancar")
    yield


app = FastAPI(title="Agente de comprensión narrativa", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[config.FRONTEND_ORIGIN],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(libros_router)
app.include_router(progreso_router)
app.include_router(timeline_router)
app.include_router(personajes_router)
app.include_router(chat_router)


@app.exception_handler(ErrorConexionExterna)
def manejar_error_conexion_externa(request: Request, exc: ErrorConexionExterna):
    """Degrada con gracia los fallos transitorios de integraciones externas (Gemini, Supabase,
    Qdrant) como un 503 explicable en vez de dejar escapar un 500 crudo con traceback: el detalle
    ya quedó logueado durante la rotación/reintento en integrations/, acá alcanza con un warning
    corto."""
    logger.warning("Fallo transitorio de integración externa en %s: %s", request.url.path, exc)
    return JSONResponse(status_code=503, content={"error": "servicio_no_disponible", "detail": str(exc)})


@app.get("/")
def salud():
    return {"status": "ok"}
