"""Prueba la pantalla Historial de ventas de la interfaz PySide6."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from src.presentation.qt_main_window import VentanaPrincipal
from src.presentation.qt_sales_history_view import MAX_DISPLAY, PantallaHistorialVentas


def _item(nombre, cantidad, precio):
    return SimpleNamespace(
        product=SimpleNamespace(name=nombre),
        quantity=Decimal(cantidad),
        unit_price=Decimal(precio),
        subtotal=Decimal(cantidad) * Decimal(precio),
    )


def _venta(id, cliente, items):
    total = sum((it.subtotal for it in items), Decimal("0"))
    return SimpleNamespace(
        id=id,
        customer=cliente,
        created_at=datetime(2026, 12, 7, 10, 30),
        items=items,
        total_amount=total,
    )


class SaleServiceFalso:
    def __init__(self, ventas):
        self.ventas = ventas
        self.consultas = []
        self.borradas = []

    def search_sales(self, query, limit=0):
        self.consultas.append((query, limit))
        encontradas = [
            v for v in self.ventas if not query or query.lower() in (v.customer or "").lower()
        ]
        return encontradas[:limit] if limit else encontradas

    def delete_sale(self, sale_id):
        self.borradas.append(sale_id)
        self.ventas = [v for v in self.ventas if v.id != sale_id]


@pytest.fixture(scope="module")
def app():
    aplicacion = QApplication.instance() or QApplication([])
    yield aplicacion


@pytest.fixture
def servicios():
    ventas = [
        _venta(1, "Juan", [_item("Tornillo", "2", "10"), _item("Clavo", "3", "5")]),
        _venta(2, "Ana", [_item("Martillo", "1", "100")]),
    ]
    return {"sale_service": SaleServiceFalso(ventas)}


def test_carga_con_limite_y_debounce(app, servicios):
    vista = PantallaHistorialVentas(servicios)
    servicio = servicios["sale_service"]

    assert servicio.consultas[0] == ("", MAX_DISPLAY + 1)
    assert vista._tabla_ventas.model().rowCount() == 2
    assert "2 ventas" in vista._info.text()

    QTest.keyClicks(vista._busqueda, "Ana")
    assert servicio.consultas[-1][0] == ""
    QTest.qWait(400)
    assert servicio.consultas[-1][0] == "Ana"
    assert vista._tabla_ventas.model().rowCount() == 1


def test_seleccion_renderiza_items(app, servicios):
    vista = PantallaHistorialVentas(servicios)

    vista._tabla_ventas.selectRow(0)

    assert vista._items_venta.id == 1
    assert vista._tabla_items.model().rowCount() == 2
    assert vista._modelo_items.item(0, 0).text() == "Tornillo"


def test_eliminar_con_confirmacion(app, servicios, monkeypatch):
    monkeypatch.setattr(
        QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes
    )
    vista = PantallaHistorialVentas(servicios)
    servicio = servicios["sale_service"]

    vista._tabla_ventas.selectRow(0)
    vista._eliminar_seleccionada()

    assert servicio.borradas == [1]
    assert vista._tabla_ventas.model().rowCount() == 1


def test_ventana_principal_crea_pantalla_historial_real(app, servicios):
    ventana = VentanaPrincipal(servicios)
    ventana.show()
    ventana.ir_a("historial")
    QTest.qWait(100)

    assert isinstance(ventana._creadas["historial"], PantallaHistorialVentas)
    ventana.close()
