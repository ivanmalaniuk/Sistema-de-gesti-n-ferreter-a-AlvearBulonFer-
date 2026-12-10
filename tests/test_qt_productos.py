"""Prueba la pantalla Productos de la interfaz PySide6."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from datetime import date
from decimal import Decimal

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from src.presentation.qt_main_window import VentanaPrincipal
from src.presentation.qt_products_view import MAX_DISPLAY, PantallaProductos


class ProductoFalso:
    def __init__(self, id, name):
        self.id = id
        self.name = name
        self.category = "Cat"
        self.supplier = "Proveedor A"
        self.code = f"C{id}"
        self.list_date = date(2026, 12, 7)
        self.supplier_price = Decimal("10.00")
        self.selling_price = Decimal("16.00")
        self.unit_quantity = 1
        self.unit_price = Decimal("16.00")
        self.price_usd = Decimal("1.00")
        self.selling_price_usd = Decimal("1.60")


class ProductServiceFalso:
    def __init__(self, productos):
        self.productos = productos
        self.consultas = []
        self.creados = []
        self.actualizados = []
        self.borrados = []

    def search_products(self, query="", supplier="", limit=0):
        self.consultas.append((query, supplier, limit))
        encontrados = [
            p
            for p in self.productos
            if query.lower() in p.name.lower()
            and (not supplier or p.supplier == supplier)
        ]
        return encontrados[:limit] if limit else encontrados

    def get_suppliers(self):
        return ["Proveedor A"]

    def create_product(self, *datos):
        self.creados.append(datos)
        return ProductoFalso(99, datos[0])

    def update_product(self, product_id, *datos):
        self.actualizados.append((product_id, *datos))

    def delete_product(self, product_id):
        self.borrados.append(product_id)


@pytest.fixture(scope="module")
def app():
    aplicacion = QApplication.instance() or QApplication([])
    yield aplicacion


@pytest.fixture
def servicios():
    productos = [ProductoFalso(i, f"Producto {i:02d}") for i in range(1, 61)]
    return {"product_service": ProductServiceFalso(productos)}


def test_tabla_usa_busqueda_sql_con_limite_y_debounce(app, servicios):
    vista = PantallaProductos(servicios)
    servicio = servicios["product_service"]

    # Carga inicial sin filtros, con LIMIT + 1 para saber si hay mas.
    assert servicio.consultas[0] == ("", "", MAX_DISPLAY + 1)
    assert vista._tabla.model().rowCount() == MAX_DISPLAY
    assert "más" in vista._notas.text()

    # El debounce espera y busca lo escrito por el usuario.
    QTest.keyClicks(vista._busqueda, "Producto 1")
    assert servicio.consultas[-1][0] == ""
    QTest.qWait(400)
    assert servicio.consultas[-1][0] == "Producto 1"


def test_auto_calculo_referencial(app, servicios):
    vista = PantallaProductos(servicios)

    vista._precio_proveedor.setText("100")
    vista._cantidad_paquete.setText("2")
    vista._auto_calcular()

    assert vista._precio_venta.text() == "160.00"
    assert vista._precio_unitario.text() == "80.00"


def test_alta_edicion_y_borrado(app, servicios, monkeypatch):
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    monkeypatch.setattr(QMessageBox, "critical", lambda *a, **k: None)
    monkeypatch.setattr(
        QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes
    )
    vista = PantallaProductos(servicios)
    servicio = servicios["product_service"]

    # Alta
    vista._nombre.setText("Tornillo")
    vista._codigo.setText("COD")
    vista._categoria.setText("Cat")
    vista._proveedor_texto.setText("Proveedor A")
    vista._precio_proveedor.setText("100")
    vista._precio_venta.setText("160")
    vista._precio_unitario.setText("160")
    vista._precio_usd.setText("2")
    vista._venta_usd.setText("3.2")
    vista._agregar()

    assert servicio.creados == [
        (
            "Tornillo",
            "Cat",
            "Proveedor A",
            date.today(),
            Decimal("100"),
            Decimal("160"),
            1,
            Decimal("160"),
            Decimal("2"),
            Decimal("3.2"),
            "COD",
        )
    ]
    assert vista._nombre.text() == ""

    # Edicion del producto elegido
    producto = servicio.productos[0]
    vista._cargar_formulario(producto)
    vista._nombre.setText("Editado")
    vista._editar()
    assert servicio.actualizados[0][0] == producto.id
    assert servicio.actualizados[0][1] == "Editado"

    # Borrado con confirmacion
    vista._cargar_formulario(producto)
    vista._eliminar()
    assert servicio.borrados == [producto.id]
    assert vista._seleccionado is None


def test_ventana_principal_crea_pantalla_productos_real(app, servicios):
    ventana = VentanaPrincipal(servicios)
    ventana.show()
    QTest.qWait(500)

    assert isinstance(ventana._creadas["productos"], PantallaProductos)
    ventana.close()


def test_encabezados_de_tabla_en_mayuscula(app, servicios):
    vista = PantallaProductos(servicios)
    modelo = vista._tabla.model()
    encabezados = [
        modelo.headerData(c, Qt.Orientation.Horizontal)
        for c in range(modelo.columnCount())
    ]
    assert encabezados
    assert all(texto == texto.upper() for texto in encabezados)
