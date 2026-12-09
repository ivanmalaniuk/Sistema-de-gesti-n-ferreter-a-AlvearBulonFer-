"""Pantalla Registrar Venta de la interfaz PySide6.

Busqueda de producto con autocompletado, tabla de items y registro de la
venta usando ProductService y SaleService. La vista nunca ejecuta SQL.

Atajos: Ctrl+F busca, Ctrl+Enter agrega el item, F2 registra la venta.
"""

from decimal import Decimal, InvalidOperation

from PySide6.QtCore import QStringListModel, Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCompleter,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableView,
    QVBoxLayout,
    QWidget,
)

MAX_RESULTADOS = 20
COLUMNAS = ("Producto", "Cantidad", "Precio unit.", "Subtotal")


from src.presentation.qt_brand_header import CabeceraLogos

class PantallaRegistrarVenta(QWidget):
    """Registra ventas con busqueda de producto y tabla de items."""

    def __init__(self, servicios=None, parent=None):
        super().__init__(parent)
        self._product_service = (servicios or {}).get("product_service")
        self._sale_service = (servicios or {}).get("sale_service")
        self._items = []  # [(product, cantidad)]
        self._resultados = {}  # nombre -> product
        self._producto = None
        self._atajos = []

        self.setObjectName("fondo")
        self._construir_ui()

    def _construir_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(16)

        titulo = QLabel("Registrar Venta")
        titulo.setObjectName("tituloPantalla")
        layout.addWidget(titulo)
        layout.addWidget(CabeceraLogos())

        tarjeta = QFrame()
        tarjeta.setObjectName("tarjeta")
        interior = QVBoxLayout(tarjeta)
        interior.setContentsMargins(24, 24, 24, 24)
        interior.setSpacing(12)

        self._busqueda = QLineEdit()
        self._busqueda.setProperty("busqueda", True)
        self._busqueda.setPlaceholderText(
            "Buscar producto por nombre o código (Ctrl+F)"
        )
        interior.addWidget(self._busqueda)

        self._completador_modelo = QStringListModel(self)
        self._completador = QCompleter(self._completador_modelo, self)
        self._completador.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self._completador.setFilterMode(Qt.MatchFlag.MatchContains)
        self._busqueda.setCompleter(self._completador)

        fila = QHBoxLayout()
        fila.setSpacing(10)
        self._cantidad = QLineEdit("1")
        self._cantidad.setFixedWidth(200)
        self._cantidad.setMinimumHeight(44)
        self._cantidad.setPlaceholderText("Cantidad (Ctrl+Enter para agregar)")
        fila.addWidget(self._cantidad)
        self._boton_agregar = QPushButton("Agregar ítem")
        self._boton_agregar.setMinimumHeight(44)
        self._boton_agregar.setProperty("secundario", True)
        self._boton_agregar.clicked.connect(self._agregar_item)
        fila.addWidget(self._boton_agregar)
        fila.addStretch(1)
        interior.addLayout(fila)

        self._modelo = QStandardItemModel(0, len(COLUMNAS), self)
        self._modelo.setHorizontalHeaderLabels(COLUMNAS)
        self._tabla = QTableView()
        self._tabla.setModel(self._modelo)
        self._tabla.setAlternatingRowColors(True)
        self._tabla.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._tabla.verticalHeader().setVisible(False)
        self._tabla.horizontalHeader().setStretchLastSection(True)
        self._tabla.setMinimumHeight(240)
        interior.addWidget(self._tabla, 1)

        self._estado_vacio = QLabel("Todavía no agregaste productos.")
        self._estado_vacio.setProperty("estado", "vacio")
        self._estado_vacio.setAlignment(Qt.AlignmentFlag.AlignCenter)
        interior.addWidget(self._estado_vacio)

        pie = QHBoxLayout()
        pie.setSpacing(12)
        self._total = QLabel("Total: $ 0.00")
        self._total.setObjectName("totalVenta")
        pie.addWidget(self._total)
        pie.addStretch(1)
        self._cliente = QLineEdit()
        self._cliente.setPlaceholderText("Cliente (opcional)")
        self._cliente.setFixedWidth(260)
        pie.addWidget(self._cliente)
        self._boton_registrar = QPushButton("Registrar venta (F2)")
        self._boton_registrar.setProperty("primario", True)
        self._boton_registrar.clicked.connect(self._registrar_venta)
        pie.addWidget(self._boton_registrar)
        interior.addLayout(pie)

        layout.addWidget(tarjeta, 1)

        self._timer_busqueda = QTimer(self)
        self._timer_busqueda.setSingleShot(True)
        self._timer_busqueda.setInterval(250)
        self._timer_busqueda.timeout.connect(self._buscar)

        self._busqueda.textEdited.connect(self._al_editar)
        self._busqueda.returnPressed.connect(self._agregar_item)
        self._completador.activated.connect(self._elegir_resultado)

        self._crear_atajo("Ctrl+F", self._enfocar_busqueda)
        self._crear_atajo("Ctrl+Return", self._agregar_item)
        self._crear_atajo("F2", self._registrar_venta)
        self._renderizar_items()

    def _crear_atajo(self, secuencia, funcion):
        atajo = QShortcut(QKeySequence(secuencia), self)
        atajo.activated.connect(funcion)
        self._atajos.append(atajo)

    def _enfocar_busqueda(self):
        self._busqueda.setFocus()
        self._busqueda.selectAll()

    def _al_editar(self, _texto):
        self._producto = None
        self._timer_busqueda.start()

    def _buscar(self):
        if self._product_service is None:
            return
        consulta = self._busqueda.text().strip()
        resultados = (
            self._product_service.search_products(consulta, limit=MAX_RESULTADOS)
            if consulta
            else []
        )
        self._resultados = {producto.name: producto for producto in resultados}
        self._completador_modelo.setStringList(list(self._resultados))
        if consulta and resultados and self._busqueda.hasFocus():
            self._completador.complete()

    def _elegir_resultado(self, nombre):
        self._producto = self._resultados.get(nombre)
        self._busqueda.setText(nombre)
        self._cantidad.setFocus()
        self._cantidad.selectAll()

    def _producto_elegido(self):
        """Devuelve el producto elegido o el primer resultado de la busqueda."""
        if self._producto is None:
            nombre = self._busqueda.text().strip()
            self._producto = self._resultados.get(nombre)
        if self._producto is None and self._resultados:
            self._producto = next(iter(self._resultados.values()))
        return self._producto

    def _leer_cantidad(self):
        try:
            return Decimal(self._cantidad.text().replace(",", ".").strip())
        except (InvalidOperation, AttributeError):
            return None

    def _agregar_item(self):
        producto = self._producto_elegido()
        if producto is None:
            QMessageBox.warning(
                self, "Advertencia", "Busque y elija un producto de la lista."
            )
            return
        cantidad = self._leer_cantidad()
        if cantidad is None or cantidad <= 0:
            QMessageBox.warning(
                self, "Advertencia", "Ingrese una cantidad válida mayor a cero."
            )
            return

        self._items.append((producto, cantidad))
        self._renderizar_items()

        # Se limpia la busqueda para no agregar el mismo producto por error.
        self._producto = None
        self._resultados = {}
        self._completador_modelo.setStringList([])
        self._busqueda.clear()
        self._cantidad.setText("1")
        self._busqueda.setFocus()

    def _renderizar_items(self):
        self._modelo.removeRows(0, self._modelo.rowCount())
        total = Decimal("0")
        for producto, cantidad in self._items:
            subtotal = (producto.unit_price * cantidad).quantize(Decimal("0.01"))
            total += subtotal
            fila = [
                QStandardItem(producto.name),
                self._item_numerico(f"{cantidad}"),
                self._item_numerico(f"{producto.unit_price:.2f}"),
                self._item_numerico(f"{subtotal:.2f}"),
            ]
            self._modelo.appendRow(fila)
        self._total.setText(f"Total: $ {total:.2f}")
        self._estado_vacio.setVisible(not self._items)
        self._tabla.setVisible(bool(self._items))

    @staticmethod
    def _item_numerico(texto):
        item = QStandardItem(texto)
        item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        return item

    def _registrar_venta(self):
        if not self._items:
            QMessageBox.warning(
                self, "Advertencia", "Agregue al menos un producto a la venta."
            )
            return
        if self._sale_service is None:
            return

        items_data = [(producto.id, cantidad) for producto, cantidad in self._items]
        cliente = self._cliente.text().strip()
        try:
            venta = self._sale_service.record_sale(items_data, cliente)
        except Exception as error:  # noqa: BLE001 - se muestra al usuario
            QMessageBox.critical(self, "Error", str(error))
            return

        QMessageBox.information(
            self,
            "Venta registrada",
            f"Venta #{venta.id} registrada.\nTotal: $ {venta.total_amount:.2f}",
        )
        self._items = []
        self._renderizar_items()
        self._cliente.clear()
