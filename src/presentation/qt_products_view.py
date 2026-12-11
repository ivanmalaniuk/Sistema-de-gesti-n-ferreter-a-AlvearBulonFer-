"""Pantalla Productos de la interfaz PySide6.

Tabla con busqueda (SQL + LIMIT, con debounce), filtro por proveedor y
formulario para alta, edicion y borrado usando ProductService.
La vista nunca ejecuta SQL.
"""

from datetime import date
from decimal import Decimal, InvalidOperation

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QStandardItem, QStandardItemModel
from src.presentation.qt_table_helpers import ajustar_columnas_producto
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableView,
    QVBoxLayout,
    QWidget,
)

MAX_DISPLAY = 50
DEBOUNCE_MS = 250
MARGEN_REFERENCIA = Decimal("1.6")

# (titulo, ancho)
COLUMNAS = (
    ("Nombre", 260),
    ("Categoría", 140),
    ("Proveedor", 140),
    ("P. Proveedor", 110),
    ("P. Venta", 110),
    ("Ud. x Paq.", 90),
    ("P. Unitario", 110),
)



class PantallaProductos(QWidget):
    """CRUD de productos con tabla, busqueda y formulario."""

    def __init__(self, servicios=None, parent=None):
        super().__init__(parent)
        self._product_service = (servicios or {}).get("product_service")
        self._settings_service = (servicios or {}).get("settings_service")
        self._productos = []
        self._seleccionado = None

        self.setObjectName("fondo")
        self._construir_ui()
        self._cargar_proveedores()
        self.actualizar()

    def _construir_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 12, 32, 32)
        layout.setSpacing(14)


        toolbar = QFrame()
        toolbar.setObjectName("tarjeta")
        fila_busqueda = QHBoxLayout(toolbar)
        fila_busqueda.setContentsMargins(16, 12, 16, 12)
        self._busqueda = QLineEdit()
        self._busqueda.setProperty("busqueda", True)
        self._busqueda.setPlaceholderText("Buscar producto (Enter para buscar ya)")
        fila_busqueda.addWidget(self._busqueda, 1)

        etiqueta = QLabel("Proveedor:")
        etiqueta.setObjectName("subtitulo")
        fila_busqueda.addWidget(etiqueta)
        self._proveedor = QComboBox()
        self._proveedor.setMinimumWidth(180)
        fila_busqueda.addWidget(self._proveedor)
        layout.addWidget(toolbar)

        self._modelo = QStandardItemModel(0, len(COLUMNAS), self)
        self._modelo.setHorizontalHeaderLabels([c[0] for c in COLUMNAS])
        self._tabla = QTableView()
        self._tabla.setModel(self._modelo)
        self._tabla.setAlternatingRowColors(True)
        self._tabla.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._tabla.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._tabla.verticalHeader().setVisible(False)
        self._tabla.horizontalHeader().setStretchLastSection(False)
        for indice, (_titulo, ancho) in enumerate(COLUMNAS):
            self._tabla.setColumnWidth(indice, ancho)
        layout.addWidget(self._tabla, 1)

        self._notas = QLabel("")
        self._notas.setObjectName("subtitulo")
        layout.addWidget(self._notas)

        layout.addWidget(self._construir_formulario())

        self._timer_busqueda = QTimer(self)
        self._timer_busqueda.setSingleShot(True)
        self._timer_busqueda.setInterval(DEBOUNCE_MS)
        self._timer_busqueda.timeout.connect(self.actualizar)

        self._busqueda.textEdited.connect(lambda _="": self._timer_busqueda.start())
        self._busqueda.returnPressed.connect(self.actualizar)
        self._proveedor.currentTextChanged.connect(self._cambiar_proveedor)

    def _construir_formulario(self):
        form = QFrame()
        form.setObjectName("tarjeta")
        grilla = QGridLayout(form)
        grilla.setContentsMargins(16, 12, 16, 12)
        grilla.setHorizontalSpacing(10)
        grilla.setVerticalSpacing(8)

        self._nombre = self._agregar_campo(grilla, 0, 0, "Nombre:")
        self._codigo = self._agregar_campo(grilla, 0, 2, "Código:")
        self._categoria = self._agregar_campo(grilla, 1, 0, "Categoría:")
        self._proveedor_texto = self._agregar_campo(grilla, 1, 2, "Proveedor:")
        self._fecha = self._agregar_campo(grilla, 2, 0, "Fecha lista (AAAA-MM-DD):")
        self._fecha.setText(date.today().isoformat())
        self._cantidad_paquete = self._agregar_campo(grilla, 2, 2, "Cant. x paquete:")
        self._cantidad_paquete.setText("1")
        self._precio_proveedor = self._agregar_campo(grilla, 3, 0, "P. proveedor ($):")
        self._precio_venta = self._agregar_campo(grilla, 3, 2, "P. venta ($):")
        self._precio_unitario = self._agregar_campo(
            grilla, 4, 0, "P. unitario ($):"
        )
        self._precio_usd = self._agregar_campo(grilla, 4, 2, "P. USD:")
        self._venta_usd = self._agregar_campo(grilla, 5, 0, "Venta USD:")
        # Campos USD legacy ocultos (issue #51): se conservan para compatibilidad interna.
        for campo in (self._precio_usd, self._venta_usd):
            campo.setText("0")
            campo.setVisible(False)
        for i in range(grilla.count()):
            item = grilla.itemAt(i)
            w = item.widget()
            if isinstance(w, QLabel) and w.text() in ("P. USD:", "Venta USD:"):
                w.setVisible(False)

        acciones = QHBoxLayout()
        acciones.setSpacing(10)
        self._boton_agregar = QPushButton("Agregar producto")
        self._boton_agregar.setProperty("primario", True)
        self._boton_agregar.clicked.connect(self._agregar)
        acciones.addWidget(self._boton_agregar)

        self._boton_editar = QPushButton("Editar")
        self._boton_editar.setEnabled(False)
        self._boton_editar.clicked.connect(self._editar)
        acciones.addWidget(self._boton_editar)

        self._boton_eliminar = QPushButton("Eliminar")
        self._boton_eliminar.setEnabled(False)
        self._boton_eliminar.clicked.connect(self._eliminar)
        acciones.addWidget(self._boton_eliminar)

        self._boton_limpiar = QPushButton("Limpiar")
        self._boton_limpiar.clicked.connect(self._limpiar)
        acciones.addWidget(self._boton_limpiar)
        acciones.addStretch(1)
        grilla.addLayout(acciones, 6, 0, 1, 4)

        self._precio_proveedor.textEdited.connect(self._auto_calcular)
        self._cantidad_paquete.textEdited.connect(self._auto_calcular)
        self._tabla.selectionModel().selectionChanged.connect(self._al_elegir)
        return form

    def _ajustar_columnas(self):
        # Producto flex; ninguna columna más angosta que su encabezado.
        ajustar_columnas_producto(
            self._tabla,
            pesos={0: 34, 1: 13, 2: 13, 3: 10, 4: 10, 5: 8, 6: 12},
            columna_flex=0,
        )

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self._ajustar_columnas()

    @staticmethod
    def _agregar_campo(grilla, fila, columna, etiqueta):
        texto = QLabel(etiqueta)
        texto.setObjectName("subtitulo")
        grilla.addWidget(texto, fila, columna)
        campo = QLineEdit()
        grilla.addWidget(campo, fila, columna + 1)
        return campo

    def _margen(self):
        # Margen por defecto 60% (issue #51: margen global eliminado)
        return Decimal("1.60")

    def _auto_calcular(self, _texto=""):
        """Completa venta y unitario como referencia rapida."""
        try:
            precio = Decimal(
                self._precio_proveedor.text().replace(",", ".").strip() or "0"
            )
            cantidad = int(self._cantidad_paquete.text().strip() or "1")
        except (InvalidOperation, ValueError):
            return
        if precio <= 0:
            return
        venta = (precio * self._margen()).quantize(Decimal("0.01"))
        self._precio_venta.setText(f"{venta}")
        if cantidad > 1:
            self._precio_unitario.setText(
                f"{(venta / Decimal(cantidad)).quantize(Decimal('0.01'))}"
            )

    def _cambiar_proveedor(self, _texto):
        self.actualizar()

    def _cargar_proveedores(self):
        if self._product_service is None:
            self._proveedor.addItem("Todos")
            return
        actual = self._proveedor.currentText()
        self._proveedor.blockSignals(True)
        self._proveedor.clear()
        self._proveedor.addItems(["Todos", *self._product_service.get_suppliers()])
        if actual and actual in [
            self._proveedor.itemText(i) for i in range(self._proveedor.count())
        ]:
            self._proveedor.setCurrentText(actual)
        self._proveedor.blockSignals(False)

    def actualizar(self):
        """Recarga la tabla con busqueda + filtro de proveedor y LIMIT."""
        if self._product_service is None:
            return
        consulta = self._busqueda.text().strip()
        proveedor = self._proveedor.currentText()
        filtro = "" if proveedor in ("", "Todos") else proveedor

        productos = self._product_service.search_products(
            consulta, filtro, limit=MAX_DISPLAY + 1
        )
        self._productos = productos[:MAX_DISPLAY]
        self._renderizar()

        if len(productos) > MAX_DISPLAY:
            self._notas.setText(
                f"... y {len(productos) - MAX_DISPLAY} productos más. "
                "Use la búsqueda para filtrar."
            )
        elif not consulta and not filtro:
            self._notas.setText(
                "No hay productos. Use 'Cargar Lista' para importar."
                if not self._productos
                else ""
            )
        else:
            self._notas.setText("")

    def _renderizar(self):
        self._modelo.removeRows(0, self._modelo.rowCount())
        for producto in self._productos:
            unitario = (
                producto.selling_price
                if producto.unit_quantity <= 1
                else producto.unit_price
            )
            self._modelo.appendRow(
                [
                    QStandardItem(producto.name),
                    QStandardItem(producto.category),
                    QStandardItem(producto.supplier),
                    self._numerico(f"${producto.supplier_price:,.2f}"),
                    self._numerico(f"${producto.selling_price:,.2f}"),
                    self._numerico(
                        str(producto.unit_quantity)
                        if producto.unit_quantity > 1
                        else "-"
                    ),
                    self._numerico(f"${unitario:,.2f}"),
                ]
            )
        self._ajustar_columnas()

    @staticmethod
    def _numerico(texto):
        item = QStandardItem(texto)
        item.setTextAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        return item

    def _al_elegir(self, *_):
        filas = self._tabla.selectionModel().selectedRows()
        if not filas:
            return
        fila = filas[0].row()
        if 0 <= fila < len(self._productos):
            self._cargar_formulario(self._productos[fila])

    def _cargar_formulario(self, producto):
        """Carga el producto elegido y habilita editar y eliminar."""
        self._seleccionado = producto.id
        self._nombre.setText(producto.name)
        self._codigo.setText(producto.code)
        self._categoria.setText(producto.category)
        self._proveedor_texto.setText(producto.supplier)
        self._fecha.setText(producto.list_date.isoformat())
        self._precio_proveedor.setText(str(producto.supplier_price))
        self._precio_venta.setText(str(producto.selling_price))
        self._cantidad_paquete.setText(str(producto.unit_quantity))
        self._precio_unitario.setText(str(producto.unit_price))
        self._precio_usd.setText(str(producto.price_usd))
        self._venta_usd.setText(str(producto.selling_price_usd))
        self._boton_editar.setEnabled(True)
        self._boton_eliminar.setEnabled(True)

    def _datos_formulario(self):
        nombre = self._nombre.text().strip()
        categoria = self._categoria.text().strip()
        proveedor = self._proveedor_texto.text().strip()
        codigo = self._codigo.text().strip()
        try:
            fecha = date.fromisoformat(self._fecha.text().strip())
        except ValueError:
            raise ValueError("Fecha inválida (AAAA-MM-DD)")
        try:
            proveedor_precio = Decimal(
                self._precio_proveedor.text().replace(",", ".").strip()
            )
            venta = Decimal(self._precio_venta.text().replace(",", ".").strip())
            cantidad = int(self._cantidad_paquete.text().strip())
            unitario = Decimal(
                self._precio_unitario.text().replace(",", ".").strip()
            )
            precio_usd = Decimal(self._precio_usd.text().replace(",", ".").strip())
            venta_usd = Decimal(self._venta_usd.text().replace(",", ".").strip())
        except (InvalidOperation, ValueError):
            raise ValueError(
                "Ingrese valores numéricos válidos en todos los campos de precio"
            )
        return (
            nombre,
            categoria,
            proveedor,
            fecha,
            proveedor_precio,
            venta,
            cantidad,
            unitario,
            precio_usd,
            venta_usd,
            codigo,
        )

    def _agregar(self):
        try:
            datos = self._datos_formulario()
            self._product_service.create_product(*datos)
        except ValueError as error:
            QMessageBox.critical(self, "Error", str(error))
            return
        self._limpiar()
        self._cargar_proveedores()
        self.actualizar()
        QMessageBox.information(self, "Éxito", "Producto agregado correctamente")

    def _editar(self):
        if self._seleccionado is None:
            return
        try:
            datos = self._datos_formulario()
            self._product_service.update_product(self._seleccionado, *datos)
        except ValueError as error:
            QMessageBox.critical(self, "Error", str(error))
            return
        self._limpiar()
        self._cargar_proveedores()
        self.actualizar()
        QMessageBox.information(self, "Éxito", "Producto actualizado correctamente")

    def _eliminar(self):
        if self._seleccionado is None:
            return
        respuesta = QMessageBox.question(
            self, "Confirmar", "¿Está seguro de eliminar este producto?"
        )
        if respuesta != QMessageBox.StandardButton.Yes:
            return
        self._product_service.delete_product(self._seleccionado)
        self._limpiar()
        self._cargar_proveedores()
        self.actualizar()
        QMessageBox.information(self, "Éxito", "Producto eliminado")

    def _limpiar(self):
        self._seleccionado = None
        for campo in (
            self._nombre,
            self._codigo,
            self._categoria,
            self._proveedor_texto,
            self._precio_proveedor,
            self._precio_venta,
            self._precio_unitario,
            self._precio_usd,
            self._venta_usd,
        ):
            campo.clear()
        self._cantidad_paquete.setText("1")
        self._fecha.setText(date.today().isoformat())
        self._boton_editar.setEnabled(False)
        self._boton_eliminar.setEnabled(False)
        self._tabla.clearSelection()
