"""Prueba la pantalla Faltantes de la interfaz PySide6."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from datetime import date, datetime
from decimal import Decimal

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from src.presentation.qt_main_window import VentanaPrincipal
from src.presentation.qt_missing_view import MAX_RESULTADOS, PantallaFaltantes


class FaltanteFalso:
    def __init__(self, id, name, supplier="", notes=""):
        self.id = id
        self.name = name
        self.supplier = supplier
        self.notes = notes
        self.created_at = datetime(2026, 12, 7, 10, 30)


class MissingServiceFalso:
    def __init__(self, items=None):
        self.items = list(items or [])
        self.agregados = []
        self.borrados = []

    def get_all_items(self):
        return list(self.items)

    def add_item(self, name, supplier="", notes=""):
        self.agregados.append((name, supplier, notes))
        nuevo = FaltanteFalso(len(self.items) + 1, name, supplier, notes)
        self.items.append(nuevo)
        return nuevo

    def delete_item(self, item_id):
        self.borrados.append(item_id)
        self.items = [item for item in self.items if item.id != item_id]


class ProductServiceFalso:
    def __init__(self, productos):
        self.productos = productos
        self.consultas = []

    def search_products(self, query="", supplier="", limit=0):
        self.consultas.append((query, supplier, limit))
        encontrados = [p for p in self.productos if query.lower() in p.name.lower()]
        return encontrados[:limit] if limit else encontrados

    def get_suppliers(self):
        return ["Proveedor A"]


def _producto(nombre="Tornillo 3/8"):
    return type(
        "Producto",
        (),
        {
            "name": nombre,
            "category": "Tornillos",
            "supplier": "Proveedor A",
            "code": "C1",
            "list_date": date(2026, 12, 7),
            "supplier_price": Decimal("10.00"),
            "selling_price": Decimal("16.00"),
            "unit_quantity": 1,
            "unit_price": Decimal("16.00"),
            "price_usd": Decimal("1.00"),
            "selling_price_usd": Decimal("1.60"),
        },
    )()


@pytest.fixture(scope="module")
def app():
    aplicacion = QApplication.instance() or QApplication([])
    yield aplicacion


@pytest.fixture
def servicios():
    return {
        "missing_service": MissingServiceFalso([FaltanteFalso(1, "Clavo")]),
        "product_service": ProductServiceFalso([_producto()]),
    }


def test_alta_manual_valida_y_agrega(app, servicios, monkeypatch):
    avisos = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: avisos.append(a))
    vista = PantallaFaltantes(servicios)
    servicio = servicios["missing_service"]

    vista._agregar_manual()  # sin nombre
    assert avisos and servicio.agregados == []

    vista._nombre.setText("Arandelo")
    vista._proveedor.setText("Proveedor B")
    vista._notas.setText("Pedir la próxima")
    vista._agregar_manual()

    assert servicio.agregados == [("Arandelo", "Proveedor B", "Pedir la próxima")]
    assert vista._nombre.text() == ""
    assert vista._tabla_faltantes.model().rowCount() == 2


def test_busqueda_en_catalogo_y_agregar_seleccionado(app, servicios):
    vista = PantallaFaltantes(servicios)
    servicio = servicios["missing_service"]

    vista._busqueda.setText("tornillo")
    vista._buscar_catalogo()

    assert servicios["product_service"].consultas == [("tornillo", "", MAX_RESULTADOS)]
    assert vista._tabla_resultados.model().rowCount() == 1

    vista._tabla_resultados.selectRow(0)
    vista._agregar_del_catalogo()

    assert servicio.agregados == [
        ("Tornillo 3/8", "Proveedor A", "Cod: C1  Lista: 2026-12-07")
    ]
    assert vista._busqueda.text() == ""
    assert vista._tabla_resultados.model().rowCount() == 0


def test_baja_con_confirmacion(app, servicios, monkeypatch):
    monkeypatch.setattr(
        QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes
    )
    vista = PantallaFaltantes(servicios)
    servicio = servicios["missing_service"]

    vista._tabla_faltantes.selectRow(0)
    vista._eliminar()

    assert servicio.borrados == [1]
    assert vista._tabla_faltantes.model().rowCount() == 0


def test_ventana_principal_crea_pantalla_faltantes_real(app, servicios):
    ventana = VentanaPrincipal(servicios)
    ventana.show()
    QTest.qWait(500)

    assert isinstance(ventana._creadas["faltantes"], PantallaFaltantes)
    ventana.close()
