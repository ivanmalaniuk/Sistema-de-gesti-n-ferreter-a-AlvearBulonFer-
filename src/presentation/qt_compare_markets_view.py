"""Pantalla Comparar Proveedores de la interfaz PySide6.

Busqueda de productos con filtro por proveedor y orden configurable, en una
tabla QTableView. Las listas con mas de 61 dias se muestran en rojo. Usa
ProductService; la vista nunca ejecuta SQL.
"""

from datetime import date, timedelta
from decimal import Decimal

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFrame,
    QGridLayout,
    QLabel,
    QLineEdit,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from src.presentation.qt_table_helpers import ajustar_columnas_producto
from src.presentation.qt_theme import ROJO

MAX_RESULTADOS = 200

SORT_OPTIONS = {
    "Producto": "name",
    "Proveedor": "supplier",
    "Precio Proveedor": "supplier_price",
    "Precio Venta": "selling_price",
    "P. Unitario": "unit_price",
    "Fecha Lista": "list_date",
}

COLUMNAS = (
    "Producto",
    "Proveedor",
    "Categoria",
    "P. Proveedor",
    "P. Venta",
    "P. Unitario",
    "Fecha Lista",
)

_DIAS_LISTA_VIEJA = 61



class PantallaCompararMercados(QWidget):
    """Compara precios por proveedor con busqueda y orden."""

    def __init__(self, servicios=None, parent=None):
        super().__init__(parent)
        self._product_service = (servicios or {}).get("product_service")
        self._resultados = []

        self.setObjectName("fondo")
        self._construir_ui()
        self._cargar_proveedores()

    def _construir_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 12, 32, 32)
        layout.setSpacing(12)

        layout.addWidget(self._construir_busqueda())
        layout.addWidget(self._construir_tabla(), 1)

        self._info = QLabel("Ingrese un término de búsqueda para comenzar")
        self._info.setObjectName("subtitulo")
        layout.addWidget(self._info)

    def _construir_busqueda(self):
        tarjeta = QFrame()
        tarjeta.setObjectName("tarjeta")
        grilla = QGridLayout(tarjeta)
        grilla.setContentsMargins(16, 12, 16, 12)
        grilla.setHorizontalSpacing(10)
        grilla.setVerticalSpacing(8)

        grilla.addWidget(self._etiqueta("Buscar producto:"), 0, 0)
        self._busqueda = QLineEdit()
        self._busqueda.setProperty("busqueda", True)
        self._busqueda.setPlaceholderText("Nombre del producto y Enter")
        self._busqueda.returnPressed.connect(self._buscar)
        grilla.addWidget(self._busqueda, 0, 1)

        grilla.addWidget(self._etiqueta("Proveedor:"), 0, 2)
        self._proveedor = QComboBox()
        self._proveedor.setMinimumWidth(140)
        self._proveedor.addItem("Todos")
        self._proveedor.currentTextChanged.connect(self._al_cambiar_filtro)
        grilla.addWidget(self._proveedor, 0, 3)

        grilla.addWidget(self._etiqueta("Ordenar por:"), 1, 0)
        self._orden = QComboBox()
        self._orden.addItems(list(SORT_OPTIONS))
        self._orden.setMinimumWidth(160)
        self._orden.currentTextChanged.connect(self._al_cambiar_orden)
        grilla.addWidget(self._orden, 1, 1)

        grilla.addWidget(self._etiqueta("Orden:"), 1, 2)
        self._sentido = QComboBox()
        self._sentido.addItems(["Ascendente", "Descendente"])
        self._sentido.setMinimumWidth(140)
        self._sentido.currentTextChanged.connect(self._al_cambiar_orden)
        grilla.addWidget(self._sentido, 1, 3)

        grilla.setColumnStretch(4, 1)
        return tarjeta

    def _construir_tabla(self):
        tarjeta = QFrame()
        tarjeta.setObjectName("tarjeta")
        interior = QVBoxLayout(tarjeta)
        interior.setContentsMargins(12, 12, 12, 12)

        self._modelo = QStandardItemModel(0, len(COLUMNAS), self)
        self._modelo.setHorizontalHeaderLabels(COLUMNAS)
        self._tabla = QTableView()
        self._tabla.setModel(self._modelo)
        self._tabla.setAlternatingRowColors(True)
        self._tabla.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self._tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._tabla.verticalHeader().setVisible(False)
        self._tabla.horizontalHeader().setStretchLastSection(False)
        self._tabla.setWordWrap(False)
        interior.addWidget(self._tabla)
        return tarjeta

    @staticmethod
    def _etiqueta(texto):
        etiqueta = QLabel(texto)
        etiqueta.setObjectName("subtitulo")
        return etiqueta

    def _cargar_proveedores(self):
        if self._product_service is None:
            return
        try:
            proveedores = self._product_service.get_suppliers()
        except Exception:  # noqa: BLE001 - sin proveedores no se bloquea
            proveedores = []
        self._proveedor.addItems(proveedores)

    def _al_cambiar_filtro(self, _texto):
        consulta = self._busqueda.text().strip()
        if consulta:
            self._buscar()

    def _al_cambiar_orden(self, _texto):
        if self._resultados:
            self._ordenar_y_renderizar()

    def _buscar(self):
        if self._product_service is None:
            return
        consulta = self._busqueda.text().strip()
        if not consulta:
            self._resultados = []
            self._info.setText("Ingrese un término de búsqueda para comenzar")
            self._renderizar()
            return

        proveedor = self._proveedor.currentText()
        filtro = "" if proveedor == "Todos" else proveedor
        self._resultados = self._product_service.search_products(
            consulta, filtro, limit=MAX_RESULTADOS
        )
        self._ordenar_y_renderizar()
        self._busqueda.setFocus()

    def _ordenar_y_renderizar(self):
        if not self._resultados:
            self._renderizar()
            return
        campo = SORT_OPTIONS.get(self._orden.currentText(), "name")
        descendente = self._sentido.currentText() == "Descendente"

        def clave(producto):
            valor = getattr(producto, campo, "")
            if campo in ("supplier_price", "selling_price", "unit_price"):
                return valor if isinstance(valor, Decimal) else Decimal(str(valor))
            if campo == "list_date":
                return str(valor) if valor else ""
            return str(valor).lower() if valor else ""

        self._resultados.sort(key=clave, reverse=descendente)
        self._renderizar()

    def _renderizar(self):
        self._modelo.removeRows(0, self._modelo.rowCount())
        if not self._resultados:
            self._info.setText("Sin resultados. Intente con otro término.")
            return

        self._info.setText(f"{len(self._resultados)} producto(s) encontrado(s)")
        limite = date.today() - timedelta(days=_DIAS_LISTA_VIEJA)
        for producto in self._resultados:
            fila = [
                QStandardItem(producto.name),
                QStandardItem(producto.supplier),
                QStandardItem(producto.category),
                self._numerico(f"$ {producto.supplier_price:,.2f}"),
                self._numerico(f"$ {producto.selling_price:,.2f}"),
                self._numerico(f"$ {producto.unit_price:,.2f}"),
                QStandardItem(str(producto.list_date)),
            ]
            if producto.list_date and producto.list_date < limite:
                for item in fila:
                    item.setForeground(QColor(ROJO))
            self._modelo.appendRow(fila)
        self._ajustar_columnas()

    def _ajustar_columnas(self):
        # Fecha lista cede espacio (pedido); Producto mantiene buena lectura.
        ajustar_columnas_producto(
            self._tabla,
            pesos={0: 28, 1: 16, 2: 14, 3: 11, 4: 11, 5: 11, 6: 9},
            columna_flex=6,
        )

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self._ajustar_columnas()

    @staticmethod
    def _numerico(texto):
        item = QStandardItem(texto)
        item.setTextAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        return item
