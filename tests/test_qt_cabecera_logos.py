"""Prueba la cabecera compartida de logos en pantallas Qt."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication, QLabel

from src.presentation.qt_brand_header import (
    ALTO_LOGO,
    ALTO_LOGO_CENTRAL,
    LOGOS,
    MARGEN_V,
    CabeceraPagina,
    _pixmaps_logo,
)
from src.presentation.qt_main_window import VentanaPrincipal


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_pixmaps_se_cachean_y_tienen_alto_esperado(app):
    uno = _pixmaps_logo()
    dos = _pixmaps_logo()
    assert uno is dos
    assert len(uno) == len(LOGOS)
    # logo.jpeg (índice 2) es más grande; el resto usa ALTO_LOGO.
    for i, p in enumerate(uno):
        esperado = ALTO_LOGO_CENTRAL if LOGOS[i] == "logo.jpeg" else ALTO_LOGO
        assert p.height() == esperado


def test_ventana_muestra_cabecera_logos_arriba_del_contenido(app):
    ventana = VentanaPrincipal(servicios={})
    cabeceras = ventana.findChildren(CabeceraPagina)
    assert len(cabeceras) == 1
    cabecera = cabeceras[0]
    labels = [w for w in cabecera.findChildren(QLabel) if w.pixmap() and not w.pixmap().isNull()]
    assert len(labels) == len(LOGOS)
    assert cabecera.height() == ALTO_LOGO_CENTRAL + MARGEN_V * 2
    assert cabecera._titulo.text() == "Registrar Venta"

    # La cabecera va en la columna de contenido, arriba del stack de paginas.
    layout_contenido = ventana._paginas.parentWidget().layout()
    assert layout_contenido.itemAt(0).widget() is cabecera
    assert layout_contenido.itemAt(1).widget() is ventana._paginas
