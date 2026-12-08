"""Prueba la pantalla Comparar mercados de la interfaz PySide6."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from src.presentation.qt_compare_markets_view import (
    MAX_RESULTADOS,
    PantallaCompararMercados,
)
from src.presentation.qt_main_window import VentanaPrincipal
from src.presentation.qt_theme import ROJO


def _producto(nombre, proveedor, precio_venta, dias_lista=1):
    precio = Decimal(precio_venta)
    return SimpleNamespace(
        name=nombre,
        supplier=proveedor,
        category="Cat",
        supplier_price=precio,
        selling_price=precio,
        unit_price=precio,
        list_date=date.today() - timedelta(days=dias_lista),
    )


class ProductServiceFalso:
    def __init__(self, productos):
        self.productos = productos
        self.consultas = []

    def get_suppliers(self):
        return ["Proveedor A", "Proveedor B"]

    def search_products(self, query="", supplier="", limit=0):
        self.consultas.append((query, supplier, limit))
        encontrados = [
            p
            for p in self.productos
            if query.lower() in p.name.lower()
            and (not supplier or p.supplier == supplier)
        ]
        return encontrados[:limit] if limit else encontrados


@pytest.fixture(scope="module")
def app():
    aplicacion = QApplication.instance() or QApplication([])
    yield aplicacion


@pytest.fixture
def servicios():
    return {
        "product_service": ProductServiceFalso(
            [
                _producto("Tornillo 3/8", "Proveedor A", "10"),
                _producto("Tornillo 1/2", "Proveedor B", "20"),
                _producto("Clavo", "Proveedor A", "5", dias_lista=90),
            ]
        )
    }


def test_busqueda_y_filtro_por_proveedor(app, servicios):
    vista = PantallaCompararMercados(servicios)
    servicio = servicios["product_service"]

    assert vista._proveedor.count() == 3  # Todos + 2 proveedores

    vista._busqueda.setText("tornillo")
    vista._buscar()
    assert servicio.consultas[-1] == ("tornillo", "", MAX_RESULTADOS)
    assert vista._tabla.model().rowCount() == 2

    vista._proveedor.setCurrentText("Proveedor A")
    assert servicio.consultas[-1] == ("tornillo", "Proveedor A", MAX_RESULTADOS)
    assert vista._tabla.model().rowCount() == 1


def test_orden_descendente_por_precio(app, servicios):
    vista = PantallaCompararMercados(servicios)
    vista._busqueda.setText("tornillo")
    vista._buscar()

    vista._orden.setCurrentText("Precio Venta")
    vista._sentido.setCurrentText("Descendente")

    assert vista._modelo.item(0, 0).text() == "Tornillo 1/2"
    assert vista._modelo.item(1, 0).text() == "Tornillo 3/8"


def test_filas_de_lista_vieja_en_rojo(app, servicios):
    vista = PantallaCompararMercados(servicios)
    vista._busqueda.setText("clavo")
    vista._buscar()

    color = vista._modelo.item(0, 0).foreground().color().name()
    assert color.lower() == QColor(ROJO).name().lower()


def test_ventana_principal_crea_pantalla_mercados_real(app, servicios):
    ventana = VentanaPrincipal(servicios)
    ventana.show()
    ventana.ir_a("mercados")
    QTest.qWait(100)

    assert isinstance(ventana._creadas["mercados"], PantallaCompararMercados)
    ventana.close()
