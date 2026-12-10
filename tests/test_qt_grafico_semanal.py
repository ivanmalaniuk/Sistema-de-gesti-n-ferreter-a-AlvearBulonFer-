"""Prueba el gráfico semanal de ventas (widget QPainter)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication

from src.presentation.qt_weekly_chart import GraficoSemanal


@pytest.fixture(scope="module")
def app():
    aplicacion = QApplication.instance() or QApplication([])
    yield aplicacion


def _semana():
    datos = [("100", "40")] * 6 + [("80", "30")]
    return [
        SimpleNamespace(
            day=date(2026, 12, 7 + i),
            gross=Decimal(gross),
            cost=Decimal("0"),
            profit=Decimal(profit),
        )
        for i, (gross, profit) in enumerate(datos)
    ]


def test_pinta_barras_sin_error(app):
    widget = GraficoSemanal()
    widget.resize(600, 180)
    widget.set_datos(_semana())

    pixmap = QPixmap(600, 180)
    widget.render(pixmap)

    # Lun-sáb son 6 barras; domingo se dibuja como texto.
    assert len(widget._barras) == 6


def test_sin_datos_no_rompe(app):
    widget = GraficoSemanal()
    widget.resize(600, 180)
    widget.set_datos([])

    pixmap = QPixmap(600, 180)
    widget.render(pixmap)

    assert widget._barras == []
