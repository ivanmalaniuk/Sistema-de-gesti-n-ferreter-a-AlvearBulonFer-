"""Prueba la pantalla Registrar Venta de la interfaz PySide6."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal
from types import SimpleNamespace

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication, QMessageBox

from src.presentation.qt_main_window import VentanaPrincipal
from src.presentation.qt_register_sale_view import (
    MAX_RESULTADOS,
    PantallaRegistrarVenta,
)


class ProductoFalso:
    def __init__(self, id, name, unit_price):
        self.id = id
        self.name = name
        self.unit_price = unit_price


class ProductServiceFalso:
    def __init__(self, productos):
        self.productos = productos
        self.consultas = []

    def search_products(self, query, supplier="", limit=0):
        self.consultas.append((query, supplier, limit))
        encontrados = [p for p in self.productos if query.lower() in p.name.lower()]
        return encontrados[:limit] if limit else encontrados


class SaleServiceFalso:
    def __init__(self):
        self.registros = []

    def record_sale(self, items_data, customer="", unit_prices=None):
        self.registros.append((items_data, customer))
        return SimpleNamespace(id=1, total_amount=Decimal("30.00"))


@pytest.fixture(scope="module")
def app():
    aplicacion = QApplication.instance() or QApplication([])
    yield aplicacion


@pytest.fixture
def servicios():
    productos = [
        ProductoFalso(1, "Tornillo 3/8", Decimal("15.00")),
        ProductoFalso(2, "Clavo 2 pulgadas", Decimal("5.00")),
    ]
    return {
        "product_service": ProductServiceFalso(productos),
        "sale_service": SaleServiceFalso(),
    }


def test_busqueda_llena_el_autocompletado(app, servicios):
    vista = PantallaRegistrarVenta(servicios)

    vista._busqueda.setText("tornillo")
    vista._buscar()

    assert vista._completador_modelo.stringList() == ["Tornillo 3/8"]
    assert servicios["product_service"].consultas == [("tornillo", "", MAX_RESULTADOS)]


def test_agregar_item_y_registrar_venta(app, servicios, monkeypatch):
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    vista = PantallaRegistrarVenta(servicios)

    vista._busqueda.setText("Tornillo 3/8")
    vista._buscar()
    vista._cantidad.setText("2")
    vista._agregar_item()

    assert vista._modelo.rowCount() == 1
    assert vista._modelo.item(0, 0).text() == "Tornillo 3/8"
    assert vista._modelo.item(0, 3).text() == "30.00"
    assert "30.00" in vista._total.text()
    # La busqueda se limpia para no agregar dos veces el mismo producto.
    assert vista._busqueda.text() == ""

    vista._cliente.setText("Juan")
    vista._registrar_venta()

    assert servicios["sale_service"].registros == [([(1, Decimal("2"))], "Juan")]
    assert vista._modelo.rowCount() == 0
    assert "0.00" in vista._total.text()


def test_registrar_sin_items_avisa_y_no_llama_al_servicio(app, servicios, monkeypatch):
    avisos = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: avisos.append(a))
    vista = PantallaRegistrarVenta(servicios)

    vista._registrar_venta()

    assert avisos
    assert servicios["sale_service"].registros == []


def test_atajos_de_teclado_y_creacion_desde_la_ventana(app, servicios):
    vista = PantallaRegistrarVenta(servicios)
    assert [atajo.key().toString() for atajo in vista._atajos] == [
        "Ctrl+F",
        "Ctrl+Return",
        "F2",
    ]

    ventana = VentanaPrincipal(servicios)
    assert isinstance(ventana._creadas["venta"], PantallaRegistrarVenta)
    ventana.close()
