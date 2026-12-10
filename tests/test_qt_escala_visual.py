"""Pruebas de la escala visual: fuente base, títulos y encabezados en mayúscula."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import Qt
from PySide6.QtGui import QStandardItemModel
from PySide6.QtWidgets import QApplication

from src.presentation.qt_table_helpers import encabezados_mayusculas
from src.presentation.qt_theme import TAMANIO_BASE_PX, hoja_de_estilos


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_fuente_base_mas_grande():
    # La escala subió ~15% respecto de 14 px.
    assert TAMANIO_BASE_PX >= 16


def test_qss_agranda_titulo_de_pantalla():
    qss = hoja_de_estilos(True)
    bloque = qss.split("QLabel#tituloPantalla", 1)[1].split("}", 1)[0]
    assert "font-size: 28px" in bloque


def test_helper_pone_encabezados_en_mayuscula(app):
    modelo = QStandardItemModel()
    modelo.setHorizontalHeaderLabels(["Producto", "Precio unit."])

    encabezados_mayusculas(modelo)

    assert modelo.headerData(0, Qt.Orientation.Horizontal) == "PRODUCTO"
    assert modelo.headerData(1, Qt.Orientation.Horizontal) == "PRECIO UNIT."
