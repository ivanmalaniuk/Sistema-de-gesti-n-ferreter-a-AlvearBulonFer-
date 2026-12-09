"""Prueba la cabecera compartida de logos en pantallas Qt."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication, QLabel

from src.presentation.qt_brand_header import ALTO_LOGO, LOGOS, CabeceraLogos, _pixmaps_logo
from src.presentation.qt_main_window import VentanaPrincipal


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_pixmaps_se_cachean_y_tienen_alto_esperado(app):
    uno = _pixmaps_logo()
    dos = _pixmaps_logo()
    assert uno is dos
    assert len(uno) == len(LOGOS)
    assert all(p.height() == ALTO_LOGO for p in uno)


def test_ventana_muestra_cabecera_logos_arriba_del_contenido(app):
    ventana = VentanaPrincipal(servicios={})
    cabeceras = ventana.findChildren(CabeceraLogos)
    assert len(cabeceras) == 1
    labels = [w for w in cabeceras[0].findChildren(QLabel) if w.pixmap() and not w.pixmap().isNull()]
    assert len(labels) == len(LOGOS)

    # La cabecera va en la columna de contenido, arriba del stack de paginas.
    layout_contenido = ventana._paginas.parentWidget().layout()
    assert layout_contenido.itemAt(0).widget() is cabeceras[0]
    assert layout_contenido.itemAt(1).widget() is ventana._paginas
