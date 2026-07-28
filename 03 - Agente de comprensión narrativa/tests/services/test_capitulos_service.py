from domain import tablas
from services import capitulos_service


def _capitulo_con_resumen(repo, book_id, seq, resumen):
    capitulo = repo.insertar(tablas.CHAPTERS, "id", {
        "book_id": book_id, "sequence_number": seq, "display_title": f"Cap {seq}",
        "chapter_type": "chapter", "content_text": "x", "start_offset": 0, "end_offset": 1,
    })
    repo.insertar(tablas.CHAPTER_SUMMARIES, "id", {
        "book_id": book_id, "chapter_id": capitulo["id"],
        "resumen_breve": f"breve {seq}", "resumen_extenso": resumen,
    })
    return capitulo


def test_los_resumenes_se_filtran_por_progreso_y_van_ordenados(repo):
    book_id = "libro-1"
    _capitulo_con_resumen(repo, book_id, 3, "tercero")
    _capitulo_con_resumen(repo, book_id, 1, "primero")
    _capitulo_con_resumen(repo, book_id, 2, "segundo")

    resultado = capitulos_service.obtener_resumenes(repo, book_id, ultimo_capitulo_permitido=2)

    assert [c["chapter_number"] for c in resultado["capitulos"]] == [1, 2]
    assert [c["resumen_extenso"] for c in resultado["capitulos"]] == ["primero", "segundo"]
    assert resultado["ultimo_capitulo_permitido"] == 2


def test_devuelve_las_dos_longitudes_del_relato(repo):
    book_id = "libro-1"
    _capitulo_con_resumen(repo, book_id, 1, "primero")

    capitulo = capitulos_service.obtener_resumenes(repo, book_id, ultimo_capitulo_permitido=1)["capitulos"][0]

    assert capitulo["resumen_breve"] == "breve 1"
    assert capitulo["resumen_extenso"] == "primero"


def test_libro_sin_sintetizar_devuelve_lista_vacia_sin_fallar(repo):
    book_id = "libro-1"
    repo.insertar(tablas.CHAPTERS, "id", {
        "book_id": book_id, "sequence_number": 1, "display_title": "Cap 1",
        "chapter_type": "chapter", "content_text": "x", "start_offset": 0, "end_offset": 1,
    })

    resultado = capitulos_service.obtener_resumenes(repo, book_id, ultimo_capitulo_permitido=1)
    assert resultado["capitulos"] == []
