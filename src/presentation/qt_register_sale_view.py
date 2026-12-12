"""Pantalla Registrar Venta de la interfaz PySide6.

Busqueda de producto con autocompletado tipo tabla, tabla de items y
registro de la venta usando ProductService y SaleService. La vista nunca
ejecuta SQL.

Atajos: Ctrl+F busca, Ctrl+Enter agrega el item, F2 registra la venta,
Supr quita el item seleccionado (con la tabla enfocada).
"""

from decimal import Decimal, InvalidOperation

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCompleter,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from src.presentation.qt_table_helpers import (
    ajustar_columnas_producto,
    aplicar_alerta_fila,
)

MAX_RESULTADOS = 12
COLUMNAS_BUSQUEDA = ("Producto", "Proveedor", "Precio prov.", "Precio venta", "Fecha lista")
COLUMNAS = ("Producto", "Cantidad", "Precio unit.", "Subtotal")


class PantallaRegistrarVenta(QWidget):
    """Registra ventas con busqueda de producto y tabla de items."""

    def __init__(self, servicios=None, parent=None):
        super().__init__(parent)
        self._product_service = (servicios or {}).get("product_service")
        self._sale_service = (servicios or {}).get("sale_service")
        self._items = []  # [(product, cantidad)]
        self._resultados = []  # productos del último resultado
        self._producto = None
        self._atajos = []

        self.setObjectName("fondo")
        self._construir_ui()

    def _construir_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 12, 32, 32)
        layout.setSpacing(16)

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

        self._modelo_busqueda = QStandardItemModel(0, len(COLUMNAS_BUSQUEDA), self)
        self._modelo_busqueda.setHorizontalHeaderLabels(COLUMNAS_BUSQUEDA)
        self._completador = QCompleter(self._modelo_busqueda, self)
        self._completador.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self._completador.setCompletionColumn(0)
        self._completador.setFilterMode(Qt.MatchFlag.MatchContains)
        self._popup = QTableView()
        self._popup.setModel(self._modelo_busqueda)
        self._popup.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._popup.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._popup.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._popup.verticalHeader().setVisible(False)
        self._popup.horizontalHeader().setVisible(True)
        self._popup.horizontalHeader().setStretchLastSection(False)
        self._popup.setAlternatingRowColors(True)
        self._completador.setPopup(self._popup)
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
        self._boton_quitar = QPushButton("Quitar ítem")
        self._boton_quitar.setMinimumHeight(44)
        self._boton_quitar.setProperty("secundario", True)
        self._boton_quitar.setEnabled(False)
        self._boton_quitar.clicked.connect(self._quitar_item)
        fila.addWidget(self._boton_quitar)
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
        self._tabla.horizontalHeader().setStretchLastSection(False)
        self._tabla.setMinimumHeight(240)
        self._tabla.setWordWrap(False)
        self._tabla.selectionModel().selectionChanged.connect(
            self._actualizar_boton_quitar
        )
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
        self._timer_busqueda.setInterval(150)
        self._timer_busqueda.timeout.connect(self._buscar)

        self._busqueda.textEdited.connect(self._al_editar)
        self._busqueda.returnPressed.connect(self._enter_busqueda)
        self._completador.activated.connect(self._elegir_indice)

        self._crear_atajo("Ctrl+F", self._enfocar_busqueda)
        self._crear_atajo("Ctrl+Return", self._agregar_item)
        self._crear_atajo("F2", self._registrar_venta)
        # Supr solo con la tabla de items enfocada.
        self._atajo_quitar = QShortcut(QKeySequence("Del"), self._tabla)
        self._atajo_quitar.setContext(Qt.ShortcutContext.WidgetShortcut)
        self._atajo_quitar.activated.connect(self._quitar_item)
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

    def _enter_busqueda(self):
        # Si el popup del completador está visible, deja que QCompleter seleccione.
        popup = self._completador.popup()
        if popup is not None and popup.isVisible():
            return
        self._agregar_item()

    def _buscar(self):
        if self._product_service is None:
            return
        consulta = self._busqueda.text().strip()
        resultados = (
            self._product_service.search_products(consulta, limit=MAX_RESULTADOS)
            if consulta
            else []
        )
        self._resultados = list(resultados)
        self._modelo_busqueda.removeRows(0, self._modelo_busqueda.rowCount())
        for producto in self._resultados:
            fila = [
                QStandardItem(str(producto.name or "")),
                QStandardItem(str(getattr(producto, "supplier", "") or "")),
                self._item_numerico(self._fmt_precio(getattr(producto, "supplier_price", None))),
                self._item_numerico(self._fmt_precio(getattr(producto, "selling_price", None))),
                QStandardItem(str(getattr(producto, "list_date", "") or "")),
            ]
            fila[0].setData(producto)
            for item in fila:
                item.setToolTip(str(producto.name or ""))
            self._modelo_busqueda.appendRow(fila)
            aplicar_alerta_fila(
                self._modelo_busqueda,
                self._modelo_busqueda.rowCount() - 1,
                getattr(producto, "list_date", None),
                len(COLUMNAS_BUSQUEDA),
            )
        self._ajustar_columnas_busqueda()
        if consulta and resultados and self._busqueda.hasFocus():
            self._completador.complete()

    def _ajustar_columnas_busqueda(self):
        ancho = max(self._busqueda.width(), 700)
        self._popup.setMinimumWidth(ancho)
        self._popup.setMinimumHeight(min(240, 38 + 30 * max(len(self._resultados), 1)))
        ajustar_columnas_producto(
            self._popup,
            pesos={0: 52, 1: 16, 2: 12, 3: 12, 4: 8},
            fijos={4: 96},
        )

    def _elegir_indice(self, indice):
        fila = indice.row() if hasattr(indice, "row") else -1
        if 0 <= fila < len(self._resultados):
            self._producto = self._resultados[fila]
            self._busqueda.setText(self._producto.name)
            self._cantidad.setFocus()
            self._cantidad.selectAll()
            return
        # compat: si vino texto
        if isinstance(indice, str):
            for producto in self._resultados:
                if producto.name == indice:
                    self._producto = producto
                    self._busqueda.setText(producto.name)
                    self._cantidad.setFocus()
                    self._cantidad.selectAll()
                    return

    def _producto_elegido(self):
        """Devuelve el producto elegido o el primer resultado de la busqueda."""
        if self._producto is None:
            nombre = self._busqueda.text().strip()
            for producto in self._resultados:
                if producto.name == nombre:
                    self._producto = producto
                    break
        if self._producto is None and self._resultados:
            self._producto = self._resultados[0]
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
        self._resultados = []
        self._modelo_busqueda.removeRows(0, self._modelo_busqueda.rowCount())
        self._busqueda.clear()
        self._cantidad.setText("1")
        self._busqueda.setFocus()

    def _quitar_item(self):
        """Quita la fila seleccionada de la venta en curso."""
        filas = self._tabla.selectionModel().selectedRows()
        if not filas:
            return
        fila = filas[0].row()
        if not 0 <= fila < len(self._items):
            return
        del self._items[fila]
        self._renderizar_items()
        if self._items:
            # La selección pasa a la fila vecina.
            self._tabla.selectRow(min(fila, len(self._items) - 1))
        else:
            self._tabla.clearSelection()
        self._actualizar_boton_quitar()

    def _actualizar_boton_quitar(self, *_):
        self._boton_quitar.setEnabled(bool(self._tabla.selectionModel().selectedRows()))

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
            for item in fila:
                item.setToolTip(str(producto.name or ""))
            self._modelo.appendRow(fila)
            aplicar_alerta_fila(
                self._modelo,
                self._modelo.rowCount() - 1,
                getattr(producto, "list_date", None),
                len(COLUMNAS),
            )
        self._total.setText(f"Total: $ {total:.2f}")
        self._estado_vacio.setVisible(not self._items)
        self._tabla.setVisible(bool(self._items))
        self._ajustar_columnas_items()
        self._actualizar_boton_quitar()

    def _ajustar_columnas_items(self):
        # Producto es la columna flex (cede espacio; encabezados vecinos no se cortan).
        ajustar_columnas_producto(
            self._tabla,
            pesos={0: 48, 1: 12, 2: 20, 3: 20},
            columna_flex=0,
        )

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self._ajustar_columnas_items()
        if self._resultados:
            self._ajustar_columnas_busqueda()

    @staticmethod
    def _item_numerico(texto):
        item = QStandardItem(texto)
        item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        return item

    @staticmethod
    def _fmt_precio(valor):
        if valor is None or valor == "":
            return ""
        try:
            return f"{Decimal(str(valor)):.2f}"
        except Exception:
            return str(valor)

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
