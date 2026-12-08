"""Prueba el mecanismo de carga de pantallas de la ventana PySide6."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from src.presentation.qt_main_window import CREACION_FONDO, VentanaPrincipal


@pytest.fixture(scope="module")
def app():
    aplicacion = QApplication.instance() or QApplication([])
    yield aplicacion


def test_carga_por_etapas_y_reutilizacion(app):
    ventana = VentanaPrincipal({})

    # Antes de mostrar la ventana solo existe Registrar Venta.
    assert list(ventana._creadas) == ["venta"]

    ventana.show()
    QTest.qWait(500)  # deja correr la cadena de QTimer.singleShot

    creadas = set(ventana._creadas)
    assert creadas == {"venta", *CREACION_FONDO}

    # Las perezosas no existen hasta entrar a su pestana.
    assert "historial" not in creadas

    ventana.ir_a("historial")
    assert "historial" in ventana._creadas

    # Se reutiliza la misma instancia; no se vuelve a crear.
    pantalla = ventana._creadas["historial"]
    ventana.ir_a("venta")
    ventana.ir_a("historial")
    assert ventana._creadas["historial"] is pantalla
    assert len(ventana._creadas) == 6

    ventana.close()
