"""Capa de almacenamiento genérica sobre archivos JSON, reutilizada por todas las entidades.

Cada "tabla" es un archivo JSON con una lista de dicts (o, en el caso de
operaciones_activas.json, un dict). Un lock por archivo envuelve el ciclo
completo de lectura-modificación-escritura de cada operación compuesta para
evitar lost updates entre sesiones concurrentes del mismo proceso.
"""
import json
import threading
from pathlib import Path
from typing import Any, Callable, Optional

_locks: dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()


def _lock_for(path: Path) -> threading.Lock:
    key = str(path.resolve())
    with _locks_guard:
        if key not in _locks:
            _locks[key] = threading.Lock()
        return _locks[key]


def _load_unlocked(path: Path, default_factory: Callable[[], Any]) -> Any:
    if not path.exists():
        return default_factory()
    with open(path, "r", encoding="utf-8") as f:
        content = f.read().strip()
    if not content:
        return default_factory()
    return json.loads(content)


def _save_unlocked(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".tmp")
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    tmp_path.replace(path)


def load(path: Path, default_factory: Callable[[], Any] = list) -> Any:
    with _lock_for(path):
        return _load_unlocked(path, default_factory)


def save(path: Path, data: Any) -> None:
    with _lock_for(path):
        _save_unlocked(path, data)


def siguiente_id(records: list[dict], campo_id: str) -> int:
    ids = [r[campo_id] for r in records]
    return max(ids, default=-1) + 1


def insertar(path: Path, campo_id: str, registro: dict) -> dict:
    with _lock_for(path):
        records = _load_unlocked(path, list)
        nuevo = dict(registro)
        nuevo[campo_id] = siguiente_id(records, campo_id)
        records.append(nuevo)
        _save_unlocked(path, records)
        return nuevo


def obtener_por_id(path: Path, campo_id: str, valor: Any) -> Optional[dict]:
    for r in load(path):
        if r.get(campo_id) == valor:
            return r
    return None


def listar(path: Path, **filtros: Any) -> list[dict]:
    records = load(path)
    filtros_activos = {k: v for k, v in filtros.items() if v is not None}
    if not filtros_activos:
        return list(records)
    return [r for r in records if all(r.get(k) == v for k, v in filtros_activos.items())]


def actualizar(path: Path, campo_id: str, valor: Any, cambios: dict) -> Optional[dict]:
    with _lock_for(path):
        records = _load_unlocked(path, list)
        for r in records:
            if r.get(campo_id) == valor:
                for k, v in cambios.items():
                    if v is not None:
                        r[k] = v
                _save_unlocked(path, records)
                return r
        return None


def eliminar(path: Path, campo_id: str, valor: Any) -> bool:
    with _lock_for(path):
        records = _load_unlocked(path, list)
        nuevos = [r for r in records if r.get(campo_id) != valor]
        if len(nuevos) == len(records):
            return False
        _save_unlocked(path, nuevos)
        return True


def agregar_vinculo(path: Path, registro: dict) -> None:
    with _lock_for(path):
        records = _load_unlocked(path, list)
        if registro not in records:
            records.append(registro)
            _save_unlocked(path, records)


def eliminar_vinculos(path: Path, **filtros: Any) -> None:
    with _lock_for(path):
        records = _load_unlocked(path, list)
        nuevos = [r for r in records if not all(r.get(k) == v for k, v in filtros.items())]
        _save_unlocked(path, nuevos)
