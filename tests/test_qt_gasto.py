"""Prueba la pantalla Registrar Gasto de la interfaz PySide6."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from src.presentation.qt_expense_view import PantallaRegistrarGasto
from src.presentation.qt_main_window import VentanaPrincipal


class ExpenseServiceFalso:
    def __init__(self):
        self.registros = []

    def record_expense(self, description, amount, date, category, supplier=""):
        self.registros.append((description, amount, date, category, supplier))
        return SimpleNamespace(amount=amount, description=description)


@pytest.fixture(scope="module")
def app():
    aplicacion = QApplication.instance() or QApplication([])
    yield aplicacion


@pytest.fixture
def servicios():
    return {"expense_service": ExpenseServiceFalso()}


def test_guardado_via_expense_service(app, servicios, monkeypatch):
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    vista = PantallaRegistrarGasto(servicios)

    vista._descripcion.setText("Compra de cemento")
    vista._monto.setText("1500,50")
    vista._fecha.setText("2026-12-07")
    vista._categoria.setCurrentText("Insumos")
    vista._registrar()

    assert servicios["expense_service"].registros == [
        ("Compra de cemento", Decimal("1500.50"), datetime(2026, 12, 7), "Insumos", "")
    ]
    # El formulario se limpia y la fecha vuelve a hoy.
    assert vista._descripcion.text() == ""
    assert vista._monto.text() == ""
    assert vista._fecha.text() == datetime.now().strftime("%Y-%m-%d")


def test_validaciones_avisan_y_no_llaman_al_servicio(app, servicios, monkeypatch):
    avisos = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: avisos.append(a[2]))
    vista = PantallaRegistrarGasto(servicios)
    servicio = servicios["expense_service"]

    vista._registrar()  # descripcion vacia
    vista._descripcion.setText("Gasto")
    vista._monto.setText("abc")
    vista._registrar()  # monto invalido
    vista._monto.setText("0")
    vista._registrar()  # monto no positivo
    vista._monto.setText("100")
    vista._fecha.setText("07/12/2026")
    vista._registrar()  # fecha invalida

    assert len(avisos) == 4
    assert servicio.registros == []


def test_ventana_principal_crea_pantalla_gasto_real(app, servicios):
    ventana = VentanaPrincipal(servicios)
    ventana.show()
    QTest.qWait(500)

    assert isinstance(ventana._creadas["gasto"], PantallaRegistrarGasto)
    ventana.close()
