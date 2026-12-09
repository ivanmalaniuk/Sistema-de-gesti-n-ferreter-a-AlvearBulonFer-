"""Pantalla Crear Boleta / Presupuesto de la interfaz PySide6.

Busqueda de productos del catalogo, carga manual de items, edicion de
cantidad y precio, total y exportacion a PDF. Usa ProductService y
generate_boleta_pdf; la vista nunca ejecuta SQL.
"""

from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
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

from src.presentation.pdf_boleta import generate_boleta_pdf
from src.presentation.qt_theme import ROJO

MAX_RESULTADOS = 15
_DIAS_LISTA_VIEJA = 61

COLUMNAS_BUSQUEDA = ("Producto", "Precio", "Proveedor")
COLUMNAS_ITEMS = ("Ítem", "Producto", "Cantidad", "P. Unitario", "Total")


from src.presentation.qt_brand_header import CabeceraLogos

class PantallaCrearBoleta(QWidget):
    """Arma una boleta o presupuesto y la exporta a PDF."""

    def __init__(self, servicios=None, parent=None):
        super().__init__(parent)
        self._product_service = (servicios or {}).get("product_service")
        self._items = []
        self._resultados = []
        self._indice_edicion = None

        self.setObjectName("fondo")
        self._construir_ui()

    def _construir_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(12)

        titulo = QLabel("Crear Boleta / Presupuesto")
        titulo.setObjectName("tituloPantalla")
        layout.addWidget(titulo)
        layout.addWidget(CabeceraLogos())
        layout.addWidget(self._construir_encabezado())
        layout.addWidget(self._construir_busqueda())
        layout.addWidget(self._construir_items(), 1)

        self._renderizar_items()

    def _construir_encabezado(self):
        tarjeta = QFrame()
        tarjeta.setObjectName("tarjeta")
        fila = QHBoxLayout(tarjeta)
        fila.setContentsMargins(16, 12, 16, 12)
        fila.setSpacing(10)

        fila.addWidget(self._etiqueta("Cliente:"))
        self._cliente = QLineEdit()
        self._cliente.setMaximumWidth(280)
        fila.addWidget(self._cliente)

        fila.addWidget(self._etiqueta("Fecha (AAAA-MM-DD):"))
        self._fecha = QLineEdit(date.today().isoformat())
        self._fecha.setMaximumWidth(160)
        fila.addWidget(self._fecha)
        fila.addStretch(1)
        return tarjeta

    def _construir_busqueda(self):
        tarjeta = QFrame()
        tarjeta.setObjectName("tarjeta")
        interior = QVBoxLayout(tarjeta)
        interior.setContentsMargins(16, 12, 16, 12)
        interior.setSpacing(8)

        fila = QHBoxLayout()
        fila.setSpacing(10)
        fila.addWidget(self._etiqueta("Agregar producto:"))
        self._busqueda = QLineEdit()
        self._busqueda.setProperty("busqueda", True)
        self._busqueda.setPlaceholderText("Buscar en el catálogo y Enter")
        self._busqueda.returnPressed.connect(self._buscar)
        fila.addWidget(self._busqueda, 1)

        self._boton_catalogo = QPushButton("Agregar seleccionado")
        self._boton_catalogo.setEnabled(False)
        self._boton_catalogo.clicked.connect(self._agregar_del_catalogo)
        fila.addWidget(self._boton_catalogo)
        interior.addLayout(fila)

        fila_manual = QHBoxLayout()
        fila_manual.setSpacing(10)
        fila_manual.addWidget(self._etiqueta("o manual:"))
        self._manual = QLineEdit()
        self._manual.setPlaceholderText("Nombre del producto")
        self._manual.returnPressed.connect(self._agregar_manual)
        fila_manual.addWidget(self._manual, 1)
        boton_manual = QPushButton("Agregar")
        boton_manual.clicked.connect(self._agregar_manual)
        fila_manual.addWidget(boton_manual)
        interior.addLayout(fila_manual)

        self._modelo_resultados = QStandardItemModel(0, len(COLUMNAS_BUSQUEDA), self)
        self._modelo_resultados.setHorizontalHeaderLabels(COLUMNAS_BUSQUEDA)
        self._tabla_resultados = QTableView()
        self._tabla_resultados.setModel(self._modelo_resultados)
        self._tabla_resultados.setAlternatingRowColors(True)
        self._tabla_resultados.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self._tabla_resultados.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self._tabla_resultados.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self._tabla_resultados.verticalHeader().setVisible(False)
        self._tabla_resultados.horizontalHeader().setStretchLastSection(True)
        self._tabla_resultados.setMinimumHeight(140)
        self._tabla_resultados.selectionModel().selectionChanged.connect(
            self._al_seleccionar_resultado
        )
        interior.addWidget(self._tabla_resultados)

        self._info_busqueda = QLabel("")
        self._info_busqueda.setObjectName("subtitulo")
        interior.addWidget(self._info_busqueda)
        return tarjeta

    def _construir_items(self):
        tarjeta = QFrame()
        tarjeta.setObjectName("tarjeta")
        interior = QVBoxLayout(tarjeta)
        interior.setContentsMargins(16, 12, 16, 12)
        interior.setSpacing(8)

        edicion = QGridLayout()
        edicion.setHorizontalSpacing(10)
        edicion.setVerticalSpacing(8)
        edicion.addWidget(self._etiqueta("Producto:"), 0, 0)
        self._edit_nombre = QLineEdit()
        edicion.addWidget(self._edit_nombre, 0, 1)
        edicion.addWidget(self._etiqueta("Cantidad:"), 0, 2)
        self._edit_cantidad = QLineEdit()
        self._edit_cantidad.setMaximumWidth(100)
        edicion.addWidget(self._edit_cantidad, 0, 3)
        edicion.addWidget(self._etiqueta("P. Unitario:"), 0, 4)
        self._edit_precio = QLineEdit()
        self._edit_precio.setMaximumWidth(130)
        edicion.addWidget(self._edit_precio, 0, 5)
        self._boton_aplicar = QPushButton("Aplicar cambios")
        self._boton_aplicar.setEnabled(False)
        self._boton_aplicar.clicked.connect(self._aplicar_cambios)
        edicion.addWidget(self._boton_aplicar, 0, 6)
        self._boton_quitar = QPushButton("Eliminar ítem")
        self._boton_quitar.setEnabled(False)
        self._boton_quitar.clicked.connect(self._eliminar_item)
        edicion.addWidget(self._boton_quitar, 0, 7)
        interior.addLayout(edicion)

        self._modelo_items = QStandardItemModel(0, len(COLUMNAS_ITEMS), self)
        self._modelo_items.setHorizontalHeaderLabels(COLUMNAS_ITEMS)
        self._tabla_items = QTableView()
        self._tabla_items.setModel(self._modelo_items)
        self._tabla_items.setAlternatingRowColors(True)
        self._tabla_items.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self._tabla_items.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self._tabla_items.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._tabla_items.verticalHeader().setVisible(False)
        self._tabla_items.horizontalHeader().setStretchLastSection(True)
        self._tabla_items.selectionModel().selectionChanged.connect(
            self._al_seleccionar_item
        )
        interior.addWidget(self._tabla_items, 1)

        pie = QHBoxLayout()
        self._total = QLabel("Total: $ 0.00")
        self._total.setObjectName("totalVenta")
        pie.addWidget(self._total)
        pie.addStretch(1)
        boton_limpiar = QPushButton("Limpiar todo")
        boton_limpiar.clicked.connect(self._limpiar_todo)
        pie.addWidget(boton_limpiar)
        self._boton_pdf = QPushButton("Exportar PDF")
        self._boton_pdf.setProperty("primario", True)
        self._boton_pdf.setEnabled(False)
        self._boton_pdf.clicked.connect(self._exportar_pdf)
        pie.addWidget(self._boton_pdf)
        interior.addLayout(pie)
        return tarjeta

    @staticmethod
    def _etiqueta(texto):
        etiqueta = QLabel(texto)
        etiqueta.setObjectName("subtitulo")
        return etiqueta

    # ---- Busqueda ----

    def _buscar(self):
        if self._product_service is None:
            return
        consulta = self._busqueda.text().strip()
        self._resultados = []
        self._modelo_resultados.removeRows(0, self._modelo_resultados.rowCount())
        self._boton_catalogo.setEnabled(False)
        if not consulta:
            self._info_busqueda.setText("")
            return

        self._resultados = self._product_service.search_products(
            consulta, limit=MAX_RESULTADOS
        )
        if not self._resultados:
            self._info_busqueda.setText("Sin resultados")
            return

        self._info_busqueda.setText("")
        limite = date.today() - timedelta(days=_DIAS_LISTA_VIEJA)
        for producto in self._resultados:
            fila = [
                QStandardItem(producto.name),
                self._numerico(f"$ {producto.selling_price:,.2f}"),
                QStandardItem(producto.supplier),
            ]
            if producto.list_date and producto.list_date < limite:
                for item in fila:
                    item.setForeground(QColor(ROJO))
            self._modelo_resultados.appendRow(fila)

    def _al_seleccionar_resultado(self, *_):
        self._boton_catalogo.setEnabled(
            bool(self._tabla_resultados.selectionModel().selectedRows())
        )

    def _agregar_del_catalogo(self):
        filas = self._tabla_resultados.selectionModel().selectedRows()
        if not filas or not (0 <= filas[0].row() < len(self._resultados)):
            return
        producto = self._resultados[filas[0].row()]
        self._items.append(
            {
                "name": producto.name,
                "qty": Decimal("1"),
                "unit_price": producto.selling_price,
            }
        )
        self._busqueda.clear()
        self._resultados = []
        self._modelo_resultados.removeRows(0, self._modelo_resultados.rowCount())
        self._info_busqueda.setText("")
        self._renderizar_items()

    def _agregar_manual(self):
        nombre = self._manual.text().strip()
        if not nombre:
            QMessageBox.warning(
                self, "Advertencia", "Ingrese el nombre del producto."
            )
            return
        self._items.append(
            {"name": nombre, "qty": Decimal("1"), "unit_price": Decimal("0")}
        )
        self._manual.clear()
        self._renderizar_items()

    # ---- Items ----

    def _renderizar_items(self):
        self._modelo_items.removeRows(0, self._modelo_items.rowCount())
        total_general = Decimal("0")
        for indice, item in enumerate(self._items):
            total = item["qty"] * item["unit_price"]
            total_general += total
            self._modelo_items.appendRow(
                [
                    QStandardItem(str(indice + 1)),
                    QStandardItem(item["name"]),
                    self._numerico(str(item["qty"])),
                    self._numerico(f"$ {item['unit_price']:,.2f}"),
                    self._numerico(f"$ {total:,.2f}"),
                ]
            )
        self._total.setText(f"Total: $ {total_general:,.2f}")
        self._boton_pdf.setEnabled(bool(self._items))
        self._tabla_items.clearSelection()
        self._limpiar_edicion()

    def _al_seleccionar_item(self, *_):
        filas = self._tabla_items.selectionModel().selectedRows()
        if not filas or not (0 <= filas[0].row() < len(self._items)):
            self._limpiar_edicion()
            return
        self._indice_edicion = filas[0].row()
        item = self._items[self._indice_edicion]
        self._edit_nombre.setText(item["name"])
        self._edit_cantidad.setText(str(item["qty"]))
        self._edit_precio.setText(f"$ {item['unit_price']:,.2f}")
        self._boton_aplicar.setEnabled(True)
        self._boton_quitar.setEnabled(True)

    def _limpiar_edicion(self):
        self._indice_edicion = None
        self._edit_nombre.clear()
        self._edit_cantidad.clear()
        self._edit_precio.clear()
        self._boton_aplicar.setEnabled(False)
        self._boton_quitar.setEnabled(False)

    def _aplicar_cambios(self):
        indice = self._indice_edicion
        if indice is None or not (0 <= indice < len(self._items)):
            return
        item = self._items[indice]
        nombre = self._edit_nombre.text().strip()
        if nombre:
            item["name"] = nombre
        item["qty"] = self._leer_cantidad(self._edit_cantidad, item["qty"])
        item["unit_price"] = self._leer_precio(self._edit_precio, item["unit_price"])
        self._renderizar_items()

    def _leer_cantidad(self, campo, anterior):
        try:
            cantidad = Decimal(campo.text().replace(",", ".").strip())
        except (InvalidOperation, ValueError):
            return anterior
        return cantidad if cantidad >= 0 else Decimal("0")

    def _leer_precio(self, campo, anterior):
        try:
            precio = Decimal(
                campo.text().replace("$", "").replace(",", "").strip()
            )
        except (InvalidOperation, ValueError):
            return anterior
        return precio if precio >= 0 else Decimal("0")

    def _eliminar_item(self):
        indice = self._indice_edicion
        if indice is None or not (0 <= indice < len(self._items)):
            return
        self._items.pop(indice)
        self._renderizar_items()

    def _limpiar_todo(self):
        self._items = []
        self._renderizar_items()

    # ---- Exportar ----

    def _exportar_pdf(self):
        if not self._items:
            QMessageBox.warning(
                self, "Advertencia", "No hay ítems en la boleta."
            )
            return

        cliente = self._cliente.text().strip()
        nombre_archivo = "".join(
            c for c in (cliente or "Consumidor Final") if c.isalnum() or c in " _-"
        )[:40]
        ruta, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar boleta PDF",
            f"Boleta {nombre_archivo}.pdf",
            "PDF (*.pdf)",
        )
        if not ruta:
            return

        items_pdf = [
            {"name": it["name"], "qty": it["qty"], "unit_price": it["unit_price"]}
            for it in self._items
        ]
        try:
            generate_boleta_pdf(
                ruta, items_pdf, cliente, self._fecha.text().strip()
            )
        except Exception as error:  # noqa: BLE001 - se muestra al usuario
            QMessageBox.critical(
                self, "Error", f"No se pudo guardar el PDF:\n{error}"
            )
            return
        QMessageBox.information(self, "Exportado", f"Boleta guardada en:\n{ruta}")

    @staticmethod
    def _numerico(texto):
        item = QStandardItem(texto)
        item.setTextAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        return item
