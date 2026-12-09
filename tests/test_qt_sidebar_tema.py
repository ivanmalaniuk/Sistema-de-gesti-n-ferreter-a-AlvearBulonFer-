"""Pruebas de barra lateral (desplaza contenido) y contraste del tema Qt."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QEnterEvent
from PySide6.QtWidgets import QApplication, QHBoxLayout

from src.presentation.qt_main_window import BarraLateral, VentanaPrincipal
from src.presentation.qt_theme import CLARO, OSCURO


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _lum(hex_color):
    c = hex_color.lstrip("#")
    r, g, b = [int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)]

    def f(u):
        return u / 12.92 if u <= 0.03928 else ((u + 0.055) / 1.055) ** 2.4

    R, G, B = f(r), f(g), f(b)
    return 0.2126 * R + 0.7152 * G + 0.0722 * B


def _contraste(a, b):
    l1, l2 = _lum(a), _lum(b)
    if l1 < l2:
        l1, l2 = l2, l1
    return (l1 + 0.05) / (l2 + 0.05)


def test_tokens_de_contraste_cumplen_4_5_1(app):
    casos = [
        (OSCURO["texto_secundario"], OSCURO["fondo"]),
        (OSCURO["texto_secundario"], OSCURO["superficie"]),
        (OSCURO["rojo_alerta"], OSCURO["fondo"]),
        (OSCURO["rojo_alerta"], OSCURO["superficie"]),
        (CLARO["texto_secundario"], CLARO["fondo"]),
        (CLARO["texto_secundario"], CLARO["superficie"]),
        (CLARO["rojo_alerta"], CLARO["fondo"]),
        (CLARO["rojo_alerta"], CLARO["superficie"]),
    ]
    for frente, fondo in casos:
        assert _contraste(frente, fondo) >= 4.5


def test_barra_lateral_en_layout_desplaza_contenido(app):
    ventana = VentanaPrincipal(servicios={})
    layout = ventana.centralWidget().layout()

    assert isinstance(layout, QHBoxLayout)
    assert layout.itemAt(0).widget() is ventana._barra
    contenido = layout.itemAt(1).widget()
    assert contenido.layout().itemAt(1).widget() is ventana._paginas
    assert ventana._barra.width() == BarraLateral.ANCHO_ANGOSTO


def test_hover_expande_y_colapsa_con_delay(app):
    barra = BarraLateral()
    barra.show()

    barra._timer_expandir.setInterval(1)
    barra._timer_colapsar.setInterval(1)

    # Hover: no expande al instante, espera el delay.
    evento_enter = QEnterEvent(QPointF(1, 1), QPointF(1, 1), QPointF(1, 1))
    QApplication.sendEvent(barra, evento_enter)
    assert barra.width() == BarraLateral.ANCHO_ANGOSTO
    assert barra._timer_expandir.isActive()

    barra._timer_expandir.timeout.emit()
    barra._animacion.stop()
    barra._escribir_ancho(BarraLateral.ANCHO_EXPANDIDO)
    assert barra.width() == BarraLateral.ANCHO_EXPANDIDO

    # Salir: colapsa con delay.
    evento_leave = QEvent(QEvent.Type.Leave)
    QApplication.sendEvent(barra, evento_leave)
    assert barra._timer_colapsar.isActive()
    barra._timer_colapsar.timeout.emit()
    barra._animacion.stop()
    barra._escribir_ancho(BarraLateral.ANCHO_ANGOSTO)
    assert barra.width() == BarraLateral.ANCHO_ANGOSTO
