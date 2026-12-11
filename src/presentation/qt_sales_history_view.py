"""Pantalla Historial de ventas de la interfaz PySide6.

Busqueda con debounce, tabla de ventas y detalle de items de la venta
seleccionada, con eliminacion. Usa SaleService; la vista nunca ejecuta SQL.
"""

from datetime import date, timedelta
from decimal import Decimal

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (
    QAbstractItemView,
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

from src.presentation.qt_table_helpers import ajustar_columnas_producto
from src.presentation.qt_weekly_chart import GraficoSemanal

MAX_DISPLAY = 200
_DEBOUNCE_MS = 250

COLUMNAS_VENTAS = ("ID", "Fecha", "Cliente", "Total", "Items")
COLUMNAS_ITEMS = ("Producto", "Cant.", "Precio unit.", "Subtotal")



class PantallaHistorialVentas(QWidget):
    """Historial de ventas registradas con detalle y eliminacion."""

    def __init__(self, servicios=None, parent=None):
        super().__init__(parent)
        self._sale_service = (servicios or {}).get("sale_service")
        self._ventas = []
        self._items_venta = None

        hoy = date.today()
        self._semana_inicio = hoy - timedelta(days=hoy.weekday())

        self.setObjectName("fondo")
        self._construir_ui()
        self._refrescar()
        self._cargar_grafico()

    def _construir_ui(self):
        from PySide6.QtWidgets import QScrollArea

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        contenido = QWidget()
        contenido.setObjectName("fondo")
        layout = QVBoxLayout(contenido)
        layout.setContentsMargins(32, 12, 32, 32)
        layout.setSpacing(12)

        layout.addWidget(self._construir_grafico())
        layout.addWidget(self._construir_barra())
        layout.addWidget(self._construir_tabla_ventas(), 1)

        etiqueta = QLabel("Items de la venta seleccionada")
        etiqueta.setObjectName("subtitulo")
        layout.addWidget(etiqueta)
        layout.addWidget(self._construir_tabla_items())

        scroll.setWidget(contenido)
        raiz.addWidget(scroll)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(_DEBOUNCE_MS)
        self._timer.timeout.connect(self._refrescar)

    def _construir_grafico(self):
        tarjeta = QFrame()
        tarjeta.setObjectName("tarjeta")
        interior = QVBoxLayout(tarjeta)
        interior.setContentsMargins(16, 12, 16, 12)
        interior.setSpacing(8)

        fila = QHBoxLayout()
        fila.setSpacing(8)

        boton_anterior = QPushButton("◀")
        boton_anterior.setToolTip("Semana anterior")
        boton_anterior.clicked.connect(lambda: self._cambiar_semana(-7))
        fila.addWidget(boton_anterior)

        self._etiqueta_semana = QLabel("")
        self._etiqueta_semana.setObjectName("subtitulo")
        fila.addWidget(self._etiqueta_semana)

        boton_siguiente = QPushButton("▶")
        boton_siguiente.setToolTip("Semana siguiente")
        boton_siguiente.clicked.connect(lambda: self._cambiar_semana(7))
        fila.addWidget(boton_siguiente)

        boton_actual = QPushButton("Semana actual")
        boton_actual.clicked.connect(self._ir_a_semana_actual)
        fila.addWidget(boton_actual)
        fila.addStretch(1)
        interior.addLayout(fila)

        self._grafico = GraficoSemanal()
        # Gráfico más alto (pedido: más alto y lista con 7 filas visibles).
        self._grafico.setMinimumHeight(260)
        self._grafico.setMaximumHeight(320)
        interior.addWidget(self._grafico)
        return tarjeta

    def _cambiar_semana(self, dias):
        self._semana_inicio += timedelta(days=dias)
        self._cargar_grafico()

    def _ir_a_semana_actual(self):
        hoy = date.today()
        self._semana_inicio = hoy - timedelta(days=hoy.weekday())
        self._cargar_grafico()

    def _cargar_grafico(self):
        fin = self._semana_inicio + timedelta(days=6)
        self._etiqueta_semana.setText(
            f"Semana del {self._semana_inicio:%d/%m/%Y} al {fin:%d/%m/%Y}"
        )
        if self._sale_service is None:
            return
        try:
            dias = self._sale_service.weekly_summary(self._semana_inicio)
        except Exception as error:  # noqa: BLE001 - se muestra al usuario
            QMessageBox.critical(self, "Error", str(error))
            dias = []
        self._grafico.set_datos(dias)

    def _refrescar_todo(self):
        self._refrescar()
        self._cargar_grafico()

    def _construir_barra(self):
        tarjeta = QFrame()
        tarjeta.setObjectName("tarjeta")
        fila = QHBoxLayout(tarjeta)
        fila.setContentsMargins(16, 12, 16, 12)
        fila.setSpacing(10)

        fila.addWidget(self._etiqueta("Buscar:"))
        self._busqueda = QLineEdit()
        self._busqueda.setPlaceholderText("Cliente, ID o fecha")
        self._busqueda.setMaximumWidth(280)
        self._busqueda.textEdited.connect(self._programar_refresco)
        self._busqueda.returnPressed.connect(self._refrescar_ahora)
        fila.addWidget(self._busqueda)

        self._info = QLabel("")
        self._info.setObjectName("subtitulo")
        fila.addWidget(self._info)
        fila.addStretch(1)

        self._boton_eliminar = QPushButton("Eliminar")
        self._boton_eliminar.setEnabled(False)
        self._boton_eliminar.clicked.connect(self._eliminar_seleccionada)
        fila.addWidget(self._boton_eliminar)

        boton_refrescar = QPushButton("Refrescar")
        boton_refrescar.clicked.connect(self._refrescar_todo)
        fila.addWidget(boton_refrescar)
        return tarjeta

    def _construir_tabla_ventas(self):
        tarjeta = QFrame()
        tarjeta.setObjectName("tarjeta")
        interior = QVBoxLayout(tarjeta)
        interior.setContentsMargins(12, 12, 12, 12)

        self._modelo_ventas = QStandardItemModel(0, len(COLUMNAS_VENTAS), self)
        self._modelo_ventas.setHorizontalHeaderLabels(COLUMNAS_VENTAS)
        self._tabla_ventas = QTableView()
        self._tabla_ventas.setModel(self._modelo_ventas)
        self._tabla_ventas.setAlternatingRowColors(True)
        self._tabla_ventas.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self._tabla_ventas.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self._tabla_ventas.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self._tabla_ventas.verticalHeader().setVisible(False)
        self._tabla_ventas.horizontalHeader().setStretchLastSection(True)
        self._tabla_ventas.setColumnWidth(0, 70)
        self._tabla_ventas.setColumnWidth(1, 150)
        self._tabla_ventas.setColumnWidth(3, 120)
        self._tabla_ventas.setColumnWidth(4, 80)
        # 7 filas visibles (ID/ventas) sin scroll interno propio.
        self._tabla_ventas.setMinimumHeight(252)
        self._tabla_ventas.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._tabla_ventas.selectionModel().selectionChanged.connect(
            self._al_seleccionar_venta
        )
        interior.addWidget(self._tabla_ventas)
        return tarjeta

    def _construir_tabla_items(self):
        tarjeta = QFrame()
        tarjeta.setObjectName("tarjeta")
        interior = QVBoxLayout(tarjeta)
        interior.setContentsMargins(12, 12, 12, 12)

        self._modelo_items = QStandardItemModel(0, len(COLUMNAS_ITEMS), self)
        self._modelo_items.setHorizontalHeaderLabels(COLUMNAS_ITEMS)
        self._tabla_items = QTableView()
        self._tabla_items.setModel(self._modelo_items)
        self._tabla_items.setAlternatingRowColors(True)
        self._tabla_items.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self._tabla_items.verticalHeader().setVisible(False)
        self._tabla_items.horizontalHeader().setStretchLastSection(False)
        self._tabla_items.setWordWrap(False)
        self._tabla_items.setMinimumHeight(130)
        interior.addWidget(self._tabla_items)
        return tarjeta

    @staticmethod
    def _etiqueta(texto):
        etiqueta = QLabel(texto)
        etiqueta.setObjectName("subtitulo")
        return etiqueta

    def _programar_refresco(self, _texto):
        self._timer.start()

    def _refrescar_ahora(self):
        self._timer.stop()
        self._refrescar()

    def _refrescar(self):
        if self._sale_service is None:
            return
        consulta = self._busqueda.text().strip()
        try:
            ventas = self._sale_service.search_sales(consulta, limit=MAX_DISPLAY + 1)
        except Exception as error:  # noqa: BLE001 - se muestra al usuario
            QMessageBox.critical(self, "Error", str(error))
            return

        self._ventas = ventas[:MAX_DISPLAY]
        total_mostrado = sum(
            (venta.total_amount for venta in self._ventas), Decimal("0")
        )
        if len(ventas) > MAX_DISPLAY:
            self._info.setText(
                f"{MAX_DISPLAY}+ ventas (mostrando {MAX_DISPLAY})  ·  "
                f"Total mostrado: $ {total_mostrado:,.2f}"
            )
        else:
            self._info.setText(
                f"{len(ventas)} ventas  ·  Total: $ {total_mostrado:,.2f}"
            )

        self._modelo_ventas.removeRows(0, self._modelo_ventas.rowCount())
        for venta in self._ventas:
            fecha = (
                venta.created_at.strftime("%Y-%m-%d %H:%M")
                if venta.created_at
                else "-"
            )
            self._modelo_ventas.appendRow(
                [
                    QStandardItem(str(venta.id)),
                    QStandardItem(fecha),
                    QStandardItem(venta.customer or "-"),
                    self._numerico(f"$ {venta.total_amount:,.2f}"),
                    self._numerico(str(len(venta.items))),
                ]
            )

        self._tabla_ventas.clearSelection()
        self._items_venta = None
        self._renderizar_items()
        self._boton_eliminar.setEnabled(False)

    def _al_seleccionar_venta(self, *_):
        filas = self._tabla_ventas.selectionModel().selectedRows()
        if not filas or not (0 <= filas[0].row() < len(self._ventas)):
            self._items_venta = None
            self._boton_eliminar.setEnabled(False)
            self._renderizar_items()
            return
        self._items_venta = self._ventas[filas[0].row()]
        self._boton_eliminar.setEnabled(True)
        self._renderizar_items()

    def _renderizar_items(self):
        self._modelo_items.removeRows(0, self._modelo_items.rowCount())
        if self._items_venta is None:
            return
        for item in self._items_venta.items:
            nombre = str(item.product.name or "")
            producto = QStandardItem(nombre)
            producto.setToolTip(nombre)
            self._modelo_items.appendRow(
                [
                    producto,
                    QStandardItem(str(item.quantity)),
                    self._numerico(f"$ {item.unit_price:,.2f}"),
                    self._numerico(f"$ {item.subtotal:,.2f}"),
                ]
            )
        self._ajustar_columnas_items()

    def _ajustar_columnas_items(self):
        # Regla compartida: Producto ~50% del ancho, resto repartido.
        ajustar_columnas_producto(
            self._tabla_items,
            pesos={0: 50, 1: 10, 2: 20, 3: 20},
            fijos={1: 70},
        )

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self._ajustar_columnas_items()

    @staticmethod
    def _numerico(texto):
        item = QStandardItem(texto)
        item.setTextAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        return item

    def _eliminar_seleccionada(self):
        filas = self._tabla_ventas.selectionModel().selectedRows()
        if not filas or not (0 <= filas[0].row() < len(self._ventas)):
            return
        venta = self._ventas[filas[0].row()]
        respuesta = QMessageBox.question(
            self,
            "Confirmar eliminación",
            f"¿Eliminar venta #{venta.id} por $ {venta.total_amount:,.2f}?\n\n"
            "Esto no se puede deshacer.",
        )
        if respuesta != QMessageBox.StandardButton.Yes:
            return
        try:
            self._sale_service.delete_sale(venta.id)
        except Exception as error:  # noqa: BLE001 - se muestra al usuario
            QMessageBox.critical(self, "Error", str(error))
            return
        self._refrescar_todo()
