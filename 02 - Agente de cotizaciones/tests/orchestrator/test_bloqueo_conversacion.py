import threading
import time

import pytest

import config
from orchestrator import bloqueo_conversacion


def _correr_en_hilos(objetivo, argumentos_por_hilo):
    """Lanza un hilo por cada tupla de argumentos y devuelve la lista de excepciones capturadas
    (una entrada por hilo, None si no hubo error) — las excepciones dentro de un hilo no se
    propagan solas al hilo principal."""
    errores = [None] * len(argumentos_por_hilo)

    def _envoltura(indice, args):
        try:
            objetivo(*args)
        except BaseException as e:
            errores[indice] = e

    hilos = [threading.Thread(target=_envoltura, args=(i, args)) for i, args in enumerate(argumentos_por_hilo)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join(timeout=5)
    return errores


def test_turno_exclusivo_serializa_el_mismo_telefono():
    contador_actual = 0
    maximo_simultaneo = 0
    lock_contador = threading.Lock()

    def trabajo(telefono):
        nonlocal contador_actual, maximo_simultaneo
        with bloqueo_conversacion.turno_exclusivo(telefono):
            with lock_contador:
                contador_actual += 1
                maximo_simultaneo = max(maximo_simultaneo, contador_actual)
            time.sleep(0.05)
            with lock_contador:
                contador_actual -= 1

    errores = _correr_en_hilos(trabajo, [("5215500000001",)] * 5)

    assert errores == [None] * 5
    assert maximo_simultaneo == 1


def test_turno_exclusivo_no_bloquea_telefonos_distintos():
    barrera = threading.Barrier(2, timeout=2)

    def trabajo(telefono):
        with bloqueo_conversacion.turno_exclusivo(telefono):
            barrera.wait()  # si estuvieran serializados por error, el otro hilo nunca llegaría a tiempo

    errores = _correr_en_hilos(trabajo, [("5215500000002",), ("5215500000003",)])

    assert errores == [None, None]


def test_turno_exclusivo_agota_timeout_sin_bloquear_para_siempre(monkeypatch):
    monkeypatch.setattr(config, "TIMEOUT_LOCK_CONVERSACION_SEGUNDOS", 0.1)
    telefono = "5215500000004"
    listo = threading.Event()
    liberar = threading.Event()

    def mantener_lock():
        with bloqueo_conversacion.turno_exclusivo(telefono):
            listo.set()
            liberar.wait(timeout=2)

    hilo = threading.Thread(target=mantener_lock)
    hilo.start()
    assert listo.wait(timeout=2)

    with pytest.raises(TimeoutError):
        with bloqueo_conversacion.turno_exclusivo(telefono):
            pass

    liberar.set()
    hilo.join(timeout=2)
