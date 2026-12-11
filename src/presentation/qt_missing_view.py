"""Pantalla Faltantes de la interfaz PySide6.

Alta desde catalogo o manual, tabla con los faltantes y baja, usando
ProductService y MissingItemService. La vista nunca ejecuta SQL.
"""

from PySide6.QtGui import QStandardItem, QStandardItemModel
from src.presentation.qt_table_helpers import ajustar_columnas_producto
from PySide6.QtWidgets import (
    QAbstractItemView,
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

MAX_RESULTADOS = 50

COLUMNAS_CATALOGO = ("Artículo", "Proveedor", "Lista")
COLUMNAS_FALTANTES = ("Artículo", "Proveedor", "Notas", "Fecha")



class PantallaFaltantes(QWidget):
    """Gestiona los articulos faltantes con alta y baja."""

    def __init__(self, servicios=None, parent=None):
        super().__init__(parent)
        self._missing_service = (servicios or {}).get("missing_service")
        self._product_service = (servicios or {}).get("product_service")
        self._resultados = []
        self._faltantes = []

        self.setObjectName("fondo")
        self._construir_ui()
        self.actualizar_lista()

    def _construir_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 12, 32, 32)
        layout.setSpacing(12)


        layout.addWidget(self._construir_catalogo())
        layout.addWidget(self._construir_manual())
        layout.addWidget(self._construir_lista(), 1)

    def _construir_catalogo(self):
        tarjeta = QFrame()
        tarjeta.setObjectName("tarjeta")
        interior = QVBoxLayout(tarjeta)
        interior.setContentsMargins(16, 12, 16, 12)
        interior.setSpacing(8)

        interior.addWidget(self._etiqueta("Agregar desde catálogo:"))

        self._busqueda = QLineEdit()
        self._busqueda.setProperty("busqueda", True)
        self._busqueda.setPlaceholderText("Buscar producto y presionar Enter")
        self._busqueda.returnPressed.connect(self._buscar_catalogo)
        interior.addWidget(self._busqueda)

        self._modelo_resultados = QStandardItemModel(0, len(COLUMNAS_CATALOGO), self)
        self._modelo_resultados.setHorizontalHeaderLabels(COLUMNAS_CATALOGO)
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
        self._tabla_resultados.horizontalHeader().setStretchLastSection(False)
        self._tabla_resultados.setMinimumHeight(150)
        interior.addWidget(self._tabla_resultados)

        fila = QHBoxLayout()
        self._info_catalogo = QLabel("")
        self._info_catalogo.setObjectName("subtitulo")
        fila.addWidget(self._info_catalogo)
        fila.addStretch(1)
        self._boton_agregar_catalogo = QPushButton("Agregar seleccionado")
        self._boton_agregar_catalogo.setEnabled(False)
        self._boton_agregar_catalogo.clicked.connect(self._agregar_del_catalogo)
        fila.addWidget(self._boton_agregar_catalogo)
        interior.addLayout(fila)

        self._tabla_resultados.selectionModel().selectionChanged.connect(
            self._habilitar_agregar
        )
        return tarjeta

    def _construir_manual(self):
        tarjeta = QFrame()
        tarjeta.setObjectName("tarjeta")
        grilla = QGridLayout(tarjeta)
        grilla.setContentsMargins(16, 12, 16, 12)
        grilla.setHorizontalSpacing(10)
        grilla.setVerticalSpacing(8)

        grilla.addWidget(self._etiqueta("Agregar manualmente:"), 0, 0, 1, 4)

        grilla.addWidget(self._etiqueta("Artículo:"), 1, 0)
        self._nombre = QLineEdit()
        grilla.addWidget(self._nombre, 1, 1)
        grilla.addWidget(self._etiqueta("Proveedor:"), 1, 2)
        self._proveedor = QLineEdit()
        grilla.addWidget(self._proveedor, 1, 3)

        grilla.addWidget(self._etiqueta("Notas:"), 2, 0)
        self._notas = QLineEdit()
        grilla.addWidget(self._notas, 2, 1)
        self._boton_manual = QPushButton("Agregar")
        self._boton_manual.clicked.connect(self._agregar_manual)
        grilla.addWidget(self._boton_manual, 2, 3)
        return tarjeta

    def _construir_lista(self):
        tarjeta = QFrame()
        tarjeta.setObjectName("tarjeta")
        interior = QVBoxLayout(tarjeta)
        interior.setContentsMargins(16, 12, 16, 12)
        interior.setSpacing(8)

        cabecera = QHBoxLayout()
        cabecera.addWidget(self._etiqueta("Faltantes actuales:"))
        self._sin_faltantes = QLabel("")
        self._sin_faltantes.setObjectName("subtitulo")
        cabecera.addWidget(self._sin_faltantes)
        cabecera.addStretch(1)
        self._boton_eliminar = QPushButton("Eliminar seleccionado")
        self._boton_eliminar.setEnabled(False)
        self._ajustar_columnas()
        self._boton_eliminar.clicked.connect(self._eliminar)
        cabecera.addWidget(self._boton_eliminar)
        interior.addLayout(cabecera)

        self._modelo_faltantes = QStandardItemModel(0, len(COLUMNAS_FALTANTES), self)
        self._modelo_faltantes.setHorizontalHeaderLabels(COLUMNAS_FALTANTES)
        self._tabla_faltantes = QTableView()
        self._tabla_faltantes.setModel(self._modelo_faltantes)
        self._tabla_faltantes.setAlternatingRowColors(True)
        self._tabla_faltantes.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self._tabla_faltantes.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self._tabla_faltantes.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self._tabla_faltantes.verticalHeader().setVisible(False)
        self._tabla_faltantes.horizontalHeader().setStretchLastSection(False)
        interior.addWidget(self._tabla_faltantes, 1)

        self._tabla_faltantes.selectionModel().selectionChanged.connect(
            self._habilitar_eliminar
        )
        return tarjeta


    def _ajustar_columnas(self):
        if hasattr(self, '_tabla_resultados'):
            ajustar_columnas_producto(self._tabla_resultados, pesos={0: 55, 1: 25, 2: 20}, columna_flex=0)
        if hasattr(self, '_tabla_faltantes'):
            ajustar_columnas_producto(self._tabla_faltantes, pesos={0: 45, 1: 20, 2: 20, 3: 15}, columna_flex=0)

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self._ajustar_columnas()
    @staticmethod
    def _etiqueta(texto):
        etiqueta = QLabel(texto)
        etiqueta.setObjectName("subtitulo")
        return etiqueta

    def _buscar_catalogo(self):
        if self._product_service is None:
            return
        consulta = self._busqueda.text().strip()
        self._resultados = (
            self._product_service.search_products(consulta, limit=MAX_RESULTADOS)
            if consulta
            else []
        )
        self._modelo_resultados.removeRows(0, self._modelo_resultados.rowCount())
        for producto in self._resultados:
            self._modelo_resultados.appendRow(
                [
                    QStandardItem(producto.name),
                    QStandardItem(producto.supplier),
                    QStandardItem(str(producto.list_date)),
                ]
            )
        self._info_catalogo.setText(
            "Sin resultados" if consulta and not self._resultados else ""
        )
        self._boton_agregar_catalogo.setEnabled(False)

    def _habilitar_agregar(self, *_):
        self._boton_agregar_catalogo.setEnabled(
            bool(self._tabla_resultados.selectionModel().selectedRows())
        )

    def _habilitar_eliminar(self, *_):
        self._boton_eliminar.setEnabled(
            bool(self._tabla_faltantes.selectionModel().selectedRows())
        )

    def _agregar_del_catalogo(self):
        filas = self._tabla_resultados.selectionModel().selectedRows()
        if not filas:
            return
        producto = self._resultados[filas[0].row()]
        self._agregar(
            nombre=producto.name,
            proveedor=producto.supplier,
            notas=f"Cod: {producto.code}  Lista: {producto.list_date}",
        )
        self._resultados = []
        self._modelo_resultados.removeRows(0, self._modelo_resultados.rowCount())
        self._busqueda.clear()
        self._info_catalogo.setText("")

    def _agregar_manual(self):
        self._agregar(
            nombre=self._nombre.text().strip(),
            proveedor=self._proveedor.text().strip(),
            notas=self._notas.text().strip(),
        )

    def _agregar(self, nombre, proveedor, notas):
        if not nombre:
            QMessageBox.warning(
                self, "Advertencia", "Ingrese el nombre del artículo."
            )
            return
        if self._missing_service is None:
            return
        try:
            self._missing_service.add_item(nombre, proveedor, notas)
        except ValueError as error:
            QMessageBox.critical(self, "Error", str(error))
            return

        self._nombre.clear()
        self._proveedor.clear()
        self._notas.clear()
        self.actualizar_lista()

    def actualizar_lista(self):
        """Recarga la tabla de faltantes con get_all_items."""
        self._faltantes = (
            self._missing_service.get_all_items()
            if self._missing_service is not None
            else []
        )
        self._modelo_faltantes.removeRows(0, self._modelo_faltantes.rowCount())
        for item in self._faltantes:
            creado = item.created_at.strftime("%d/%m/%Y") if item.created_at else ""
            self._modelo_faltantes.appendRow(
                [
                    QStandardItem(item.name),
                    QStandardItem(item.supplier),
                    QStandardItem(item.notes),
                    QStandardItem(creado),
                ]
            )
        self._sin_faltantes.setText(
            "No hay artículos faltantes registrados." if not self._faltantes else ""
        )
        self._boton_eliminar.setEnabled(False)
        self._ajustar_columnas()

    def _eliminar(self):
        filas = self._tabla_faltantes.selectionModel().selectedRows()
        if not filas:
            return
        item = self._faltantes[filas[0].row()]
        respuesta = QMessageBox.question(
            self, "Confirmar", f"¿Eliminar el faltante '{item.name}'?"
        )
        if respuesta != QMessageBox.StandardButton.Yes:
            return
        self._missing_service.delete_item(item.id)
        self.actualizar_lista()
