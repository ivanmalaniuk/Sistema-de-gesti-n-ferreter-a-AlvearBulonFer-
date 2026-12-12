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
    def __init__(self, id, name, unit_price, supplier="Prov", supplier_price=None, list_date="2026-01-01"):
        self.id = id
        self.name = name
        self.unit_price = unit_price
        self.supplier = supplier
        self.supplier_price = supplier_price if supplier_price is not None else unit_price
        self.selling_price = unit_price
        self.list_date = list_date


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

    assert vista._modelo_busqueda.rowCount() == 1
    assert vista._modelo_busqueda.item(0, 0).text() == "Tornillo 3/8"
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


def test_busqueda_muestra_columnas_y_alerta_roja_por_antiguedad(app, monkeypatch):
    from datetime import date
    productos = [
        ProductoFalso(1, "Tornillo viejo", Decimal("10.00"), supplier="Otto", supplier_price=Decimal("5.00"), list_date="2025-01-01"),
        ProductoFalso(2, "Tornillo nuevo", Decimal("12.00"), supplier="Otto", supplier_price=Decimal("6.00"), list_date=date.today().isoformat()),
    ]
    servicios = {"product_service": ProductServiceFalso(productos), "sale_service": SaleServiceFalso()}
    vista = PantallaRegistrarVenta(servicios)
    vista._busqueda.setText("Tornillo")
    vista._buscar()

    assert vista._modelo_busqueda.columnCount() == 5
    assert vista._modelo_busqueda.item(0, 1).text() == "Otto"
    assert vista._modelo_busqueda.item(0, 4).text() == "2025-01-01"
    # viejo (>61 dias) rojo
    from src.presentation.qt_table_helpers import _tema_oscuro, color_alerta_lista
    esperado = color_alerta_lista(_tema_oscuro()).name().lower()
    rojo = vista._modelo_busqueda.item(0, 0).foreground().color().name().lower()
    assert rojo == esperado
    # nuevo no rojo (usa color por defecto, sin foreground rojo)
    nuevo = vista._modelo_busqueda.item(1, 0).foreground().color().name().lower()
    assert nuevo != esperado


def test_item_agregado_viejo_se_marca_rojo(app, monkeypatch):
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: None)
    productos = [ProductoFalso(1, "Bulon viejo", Decimal("10.00"), list_date="2024-01-01")]
    servicios = {"product_service": ProductServiceFalso(productos), "sale_service": SaleServiceFalso()}
    vista = PantallaRegistrarVenta(servicios)
    vista._busqueda.setText("Bulon")
    vista._buscar()
    vista._agregar_item()
    assert vista._modelo.rowCount() == 1
    from src.presentation.qt_table_helpers import _tema_oscuro, color_alerta_lista
    esperado = color_alerta_lista(_tema_oscuro()).name().lower()
    assert vista._modelo.item(0, 0).foreground().color().name().lower() == esperado


def test_fecha_invalida_no_se_marca_roja_y_columnas_busqueda(app):
    productos = [
        ProductoFalso(1, "Tornillo raro", Decimal("10.00"), supplier="Otto", supplier_price=Decimal("5.00"), list_date=""),
        ProductoFalso(2, "Tornillo mal", Decimal("10.00"), supplier="Otto", supplier_price=Decimal("5.00"), list_date="no-fecha"),
    ]
    servicios = {"product_service": ProductServiceFalso(productos), "sale_service": SaleServiceFalso()}
    vista = PantallaRegistrarVenta(servicios)
    vista.resize(900, 500)
    vista._busqueda.setText("Tornillo")
    vista._buscar()
    from src.presentation.qt_table_helpers import _tema_oscuro, color_alerta_lista
    esperado = color_alerta_lista(_tema_oscuro()).name().lower()
    assert vista._modelo_busqueda.item(0, 0).foreground().color().name().lower() != esperado
    assert vista._modelo_busqueda.item(1, 0).foreground().color().name().lower() != esperado
    # producto ocupa ~50% y ninguna columna corta su encabezado
    vista._ajustar_columnas_busqueda()
    ancho_producto = vista._popup.columnWidth(0)
    ancho_fecha = vista._popup.columnWidth(4)
    ancho_total = sum(vista._popup.columnWidth(i) for i in range(vista._modelo_busqueda.columnCount()))
    assert ancho_producto >= int(ancho_total * 0.40)
    from src.presentation.qt_table_helpers import _ancho_minimo_encabezado
    assert ancho_fecha >= _ancho_minimo_encabezado(vista._popup, 4)


def test_quitar_item_por_boton_y_supr(app, servicios):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    vista = PantallaRegistrarVenta(servicios)
    vista.show()
    for _id, _nombre, precio in [(1, "A", "15"), (2, "B", "5"), (3, "C", "10")]:
        vista._producto = ProductoFalso(_id, _nombre, Decimal(precio))
        vista._cantidad.setText("1")
        vista._agregar_item()
    assert vista._modelo.rowCount() == 3
    assert not vista._boton_quitar.isEnabled()

    # Quitar la 2.a fila con el boton: quedan 2 y total 25.
    vista._tabla.selectRow(1)
    assert vista._boton_quitar.isEnabled()
    vista._boton_quitar.click()
    assert vista._modelo.rowCount() == 2
    assert [vista._modelo.item(f, 0).text() for f in range(2)] == ["A", "C"]
    assert vista._total.text() == "Total: $ 25.00"

    # Quitar con Supr con la tabla enfocada: queda 1 y total 10.
    vista._tabla.setFocus()
    app.processEvents()
    vista._tabla.selectRow(0)
    app.processEvents()
    QTest.keyClick(vista._tabla, Qt.Key.Key_Delete)
    app.processEvents()
    assert vista._modelo.rowCount() == 1
    assert vista._total.text() == "Total: $ 10.00"
    vista.close()
