"""Prueba la pantalla Crear Boleta de la interfaz PySide6."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal
from types import SimpleNamespace

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from src.presentation import qt_boleta_view
from src.presentation.qt_boleta_view import PantallaCrearBoleta
from src.presentation.qt_main_window import VentanaPrincipal


def _producto(nombre, precio="16.00"):
    return SimpleNamespace(
        name=nombre,
        supplier="Proveedor A",
        selling_price=Decimal(precio),
        list_date=None,
    )


class ProductServiceFalso:
    def __init__(self, productos):
        self.productos = productos
        self.consultas = []

    def search_products(self, query="", supplier="", limit=0):
        self.consultas.append((query, supplier, limit))
        encontrados = [p for p in self.productos if query.lower() in p.name.lower()]
        return encontrados[:limit] if limit else encontrados


@pytest.fixture(scope="module")
def app():
    aplicacion = QApplication.instance() or QApplication([])
    yield aplicacion


@pytest.fixture
def servicios():
    return {
        "product_service": ProductServiceFalso(
            [_producto("Tornillo"), _producto("Martillo", "150.00")]
        )
    }


def test_agregar_desde_catalogo(app, servicios):
    vista = PantallaCrearBoleta(servicios)

    vista._busqueda.setText("tornillo")
    vista._buscar()
    assert vista._modelo_busqueda.rowCount() == 1

    vista._agregar_producto_elegido()

    assert vista._items[0]["name"] == "Tornillo"
    assert vista._items[0]["qty"] == Decimal("1")
    assert vista._items[0]["unit_price"] == Decimal("16.00")
    assert vista._tabla_items.model().rowCount() == 1
    assert "16.00" in vista._total.text()
    # Se limpia la busqueda para evitar duplicados.
    assert vista._modelo_busqueda.rowCount() == 0
    assert vista._busqueda.text() == ""


def test_alta_manual_edicion_y_eliminacion(app, servicios, monkeypatch):
    avisos = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: avisos.append(a))
    vista = PantallaCrearBoleta(servicios)

    vista._agregar_manual()  # sin nombre
    assert avisos and vista._items == []

    vista._manual_nombre.setText("Clavo")
    vista._manual_precio.setText("0")
    vista._manual_cantidad.setText("1")
    vista._agregar_manual()
    assert vista._items[-1] == {
        "name": "Clavo",
        "qty": Decimal("1"),
        "unit_price": Decimal("0"),
    }

    # Edicion del item manual
    vista._tabla_items.selectRow(0)
    vista._edit_cantidad.setText("3")
    vista._edit_precio.setText("$ 5.00")
    vista._aplicar_cambios()
    assert vista._items[0]["qty"] == Decimal("3")
    assert vista._items[0]["unit_price"] == Decimal("5.00")
    assert "15.00" in vista._total.text()

    # Eliminacion
    vista._tabla_items.selectRow(0)
    vista._eliminar_item()
    assert vista._items == []
    assert not vista._boton_pdf.isEnabled()


def test_exportar_pdf(app, servicios, monkeypatch, tmp_path):
    llamadas = []
    monkeypatch.setattr(
        qt_boleta_view,
        "generate_boleta_pdf",
        lambda ruta, items, cliente, fecha: llamadas.append(
            (ruta, items, cliente, fecha)
        ),
    )
    monkeypatch.setattr(
        qt_boleta_view.QFileDialog,
        "getSaveFileName",
        lambda *a, **k: (str(tmp_path / "boleta.pdf"), ""),
    )
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)

    vista = PantallaCrearBoleta(servicios)
    vista._cliente.setText("Juan Perez")
    vista._fecha.setText("2026-12-07")
    vista._manual_nombre.setText("Clavo")
    vista._manual_precio.setText("0")
    vista._agregar_manual()
    vista._exportar_pdf()

    ruta, items, cliente, fecha = llamadas[0]
    assert ruta.endswith("boleta.pdf")
    assert cliente == "Juan Perez"
    assert fecha == "2026-12-07"
    assert items == [{"name": "Clavo", "qty": Decimal("1"), "unit_price": Decimal("0")}]


def test_ventana_principal_crea_pantalla_boleta_real(app, servicios):
    ventana = VentanaPrincipal(servicios)
    ventana.show()
    ventana.ir_a("boleta")
    QTest.qWait(100)

    assert isinstance(ventana._creadas["boleta"], PantallaCrearBoleta)
    ventana.close()
