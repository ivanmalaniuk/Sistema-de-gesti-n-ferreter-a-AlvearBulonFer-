"""Pantalla Cargar Lista de Precios de la interfaz PySide6.

Lee un archivo XLSX/XLS (formato simple o FGP) en un hilo con progreso y lo
importa con ListService, sin bloquear la interfaz. openpyxl y xlrd se importan
solo al leer el archivo. La vista nunca ejecuta SQL.
"""

from datetime import date
from decimal import Decimal, InvalidOperation

from PySide6.QtCore import QObject, Qt, QThread, Signal
from PySide6.QtGui import QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from src.presentation.qt_table_helpers import ajustar_columnas_producto, aplicar_alerta_fila

COLUMNAS_LISTAS = ["Proveedor", "Fecha lista", "Archivo"]


def leer_archivo(ruta):
    """Lee las filas de un XLSX/XLS. Importa openpyxl/xlrd solo aqui."""
    ruta = str(ruta)
    if ruta.lower().endswith(".xlsx"):
        import openpyxl

        libro = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
        hoja = libro.active
        filas = list(hoja.iter_rows(values_only=True))
        libro.close()
        return filas
    if ruta.lower().endswith(".xls"):
        import xlrd

        libro = xlrd.open_workbook(ruta)
        hoja = libro.sheet_by_index(0)
        return [tuple(hoja.row_values(i)) for i in range(hoja.nrows)]
    raise ValueError("Formato no soportado. Use .xlsx o .xls")


def _texto(valor):
    return "" if valor is None else str(valor).strip()


def _decimal(valor):
    try:
        return Decimal(str(valor))
    except (InvalidOperation, TypeError, ValueError):
        return None


def _es_fila_codigo(fila):
    return bool(fila) and _texto(fila[0]).lower().startswith(("codigo", "código"))


def _fgp_valido(filas, idx):
    """Verifica que el encabezado FGP tenga Detalle y Descripcion."""
    encabezado = filas[idx] if idx < len(filas) else []
    pistas = [_texto(c).lower() for c in (encabezado[1:4] if encabezado else [])]
    return any("detalle" in p for p in pistas) and any(
        "descripc" in p for p in pistas
    )


def _parsear_fgp(filas, encabezado):
    """Formato FGP: Codigo, Detalle, Descripcion, ..., Precio con IVA (col 5)."""
    productos = []
    for fila in filas[encabezado + 1:]:
        if not fila or len(fila) < 6:
            continue
        detalle = _texto(fila[1])
        descripcion = _texto(fila[2])
        if not descripcion:
            continue
        nombre = f"{detalle} - {descripcion}" if detalle else descripcion
        precio = _decimal(fila[5])
        if precio is None or precio <= 0:
            continue
        productos.append(
            {
                "name": nombre,
                "category": detalle,
                "supplier_price": precio,
                "code": _texto(fila[0]),
            }
        )
    return productos


def _parsear_simple(filas):
    """Formato simple: col0 nombre, col1 categoria, col2 precio proveedor."""
    if not filas:
        return []
    inicio = 0
    primera = filas[0]
    # Si la primera fila no tiene numero en la columna de precio, es encabezado.
    if primera and len(primera) >= 3 and _decimal(primera[2]) is None:
        inicio = 1

    productos = []
    for fila in filas[inicio:]:
        if not fila or len(fila) < 3:
            continue
        nombre = _texto(fila[0])
        if not nombre or nombre.lower() in ("total", "subtotal"):
            continue
        categoria = _texto(fila[1])
        precio = _decimal(fila[2])
        if precio is None or precio <= 0:
            continue
        if categoria and nombre != categoria:
            nombre = f"{categoria} - {nombre}"
        productos.append(
            {
                "name": nombre,
                "category": categoria,
                "supplier_price": precio,
                "code": "",
            }
        )
    return productos


def parsear_filas(filas):
    """Detecta el formato (FGP o simple) y devuelve los productos a importar."""
    for i, fila in enumerate(filas):
        if _es_fila_codigo(fila) and _fgp_valido(filas, i):
            return _parsear_fgp(filas, i)
    return _parsear_simple(filas)


class _TrabajoLectura(QObject):
    terminado = Signal(list)
    fallo = Signal(str)

    def __init__(self, ruta):
        super().__init__()
        self._ruta = ruta

    def ejecutar(self):
        try:
            self.terminado.emit(parsear_filas(leer_archivo(self._ruta)))
        except Exception as error:  # noqa: BLE001 - se muestra al usuario
            self.fallo.emit(str(error))


class _TrabajoImportacion(QObject):
    progreso = Signal(int, int)
    terminado = Signal(dict)
    fallo = Signal(str)

    def __init__(self, servicio, filas, proveedor, fecha, usd, margen, archivo):
        super().__init__()
        self._servicio = servicio
        self._filas = filas
        self._proveedor = proveedor
        self._fecha = fecha
        self._usd = usd
        self._margen = margen
        self._archivo = archivo

    def ejecutar(self):
        try:
            resultado = self._servicio.import_from_xls_rows(
                self._filas,
                self._proveedor,
                self._fecha,
                self._usd,
                self._margen,
                filename=self._archivo,
                progress=lambda hecho, total: self.progreso.emit(hecho, total),
            )
            self.terminado.emit(resultado)
        except Exception as error:  # noqa: BLE001 - se muestra al usuario
            self.fallo.emit(str(error))



class PantallaCargarLista(QWidget):
    """Lee e importa listas de precios XLSX/XLS en segundo plano."""

    def __init__(self, servicios=None, parent=None):
        super().__init__(parent)
        self._list_service = (servicios or {}).get("list_service")
        self._settings_service = (servicios or {}).get("settings_service")
        self._ruta = ""
        self._preview = []
        self._hilo = None
        self._trabajador = None

        self.setObjectName("fondo")
        self._construir_ui()
        self._cargar_inicial()

    def _construir_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 12, 32, 32)
        layout.setSpacing(14)


        layout.addWidget(self._construir_archivo())
        layout.addWidget(self._construir_datos())

        self._resumen = QLabel("Seleccione un archivo Excel para comenzar")
        self._resumen.setObjectName("subtitulo")
        self._resumen.setWordWrap(True)
        self._resumen.setMinimumHeight(120)
        layout.addWidget(self._resumen)

        self._barra = QProgressBar()
        self._barra.setVisible(False)
        layout.addWidget(self._barra)

        self._boton_importar = QPushButton("Importar lista")
        self._boton_importar.setProperty("primario", True)
        self._boton_importar.setEnabled(False)
        self._boton_importar.clicked.connect(self._importar)
        layout.addWidget(self._boton_importar)
        layout.addWidget(self._construir_listas(), 1)

    def _construir_listas(self):
        tarjeta = QFrame()
        tarjeta.setObjectName("tarjeta")
        interior = QVBoxLayout(tarjeta)
        interior.setContentsMargins(16, 12, 16, 12)
        interior.setSpacing(8)

        cabecera = QHBoxLayout()
        cabecera.addWidget(self._etiqueta("Listas ya cargadas:"))
        cabecera.addStretch(1)
        self._boton_eliminar_lista = QPushButton("Eliminar Lista")
        self._boton_eliminar_lista.setEnabled(False)
        self._boton_eliminar_lista.clicked.connect(self._eliminar_lista)
        cabecera.addWidget(self._boton_eliminar_lista)
        interior.addLayout(cabecera)

        self._modelo_listas = QStandardItemModel(0, len(COLUMNAS_LISTAS), self)
        self._modelo_listas.setHorizontalHeaderLabels(COLUMNAS_LISTAS)
        self._tabla_listas = QTableView()
        self._tabla_listas.setModel(self._modelo_listas)
        self._tabla_listas.setAlternatingRowColors(True)
        self._tabla_listas.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self._tabla_listas.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self._tabla_listas.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self._tabla_listas.verticalHeader().setVisible(False)
        self._tabla_listas.horizontalHeader().setStretchLastSection(False)
        self._tabla_listas.setMinimumHeight(150)
        interior.addWidget(self._tabla_listas, 1)

        self._tabla_listas.selectionModel().selectionChanged.connect(
            self._habilitar_eliminar_lista
        )
        return tarjeta

    def _cargar_listas(self):
        """Muestra las listas ya cargadas, de la fecha de lista mas nueva a la mas vieja."""
        self._modelo_listas.removeRows(0, self._modelo_listas.rowCount())
        if self._list_service is None:
            return
        try:
            listas = sorted(
                self._list_service.get_uploaded_lists(),
                key=lambda lista: lista.list_date,
                reverse=True,
            )
        except Exception:  # noqa: BLE001 - sin listas no se bloquea la pantalla
            return
        for lista in listas:
            fecha = lista.list_date.isoformat() if lista.list_date else ""
            items = [
                QStandardItem(lista.supplier),
                QStandardItem(fecha),
                QStandardItem(lista.filename),
            ]
            items[0].setData(lista.id, Qt.ItemDataRole.UserRole)
            items[0].setToolTip(lista.supplier)
            items[1].setToolTip(fecha)
            items[2].setToolTip(lista.filename)
            self._modelo_listas.appendRow(items)
            aplicar_alerta_fila(
                self._modelo_listas,
                self._modelo_listas.rowCount() - 1,
                lista.list_date,
                len(COLUMNAS_LISTAS),
            )
        self._habilitar_eliminar_lista()

    def _lista_seleccionada(self):
        """Devuelve (id, proveedor, fecha) de la lista elegida, o None."""
        filas = self._tabla_listas.selectionModel().selectedRows()
        if not filas:
            return None
        fila = filas[0].row()
        id_lista = self._modelo_listas.item(fila, 0).data(Qt.ItemDataRole.UserRole)
        return (
            id_lista,
            self._modelo_listas.item(fila, 0).text(),
            self._modelo_listas.item(fila, 1).text(),
        )

    def _habilitar_eliminar_lista(self, *_):
        self._boton_eliminar_lista.setEnabled(self._lista_seleccionada() is not None)

    def _eliminar_lista(self):
        elegida = self._lista_seleccionada()
        if elegida is None or self._list_service is None:
            return
        id_lista, proveedor, fecha = elegida
        respuesta = QMessageBox.question(
            self,
            "Eliminar lista",
            f"¿Eliminar la lista {proveedor} del {fecha}?\n"
            "Se borran todos sus productos (los ya vendidos se conservan).",
        )
        if respuesta != QMessageBox.StandardButton.Yes:
            return
        try:
            borrados = self._list_service.delete_uploaded_list(id_lista)
        except Exception as error:  # noqa: BLE001 - se muestra al usuario
            QMessageBox.critical(
                self, "Error", f"No se pudo eliminar la lista:\n{error}"
            )
            return
        self._cargar_listas()
        QMessageBox.information(
            self,
            "Lista eliminada",
            f"Se eliminaron {borrados} productos de la lista {proveedor} del {fecha}.",
        )

    def _ajustar_columnas(self):
        ajustar_columnas_producto(self._tabla_listas, pesos={0: 30, 1: 15, 2: 55})

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self._ajustar_columnas()

    def _construir_archivo(self):
        tarjeta = QFrame()
        tarjeta.setObjectName("tarjeta")
        fila = QHBoxLayout(tarjeta)
        fila.setContentsMargins(16, 12, 16, 12)
        fila.setSpacing(10)

        self._boton_archivo = QPushButton("Seleccionar archivo...")
        self._boton_archivo.clicked.connect(self._seleccionar_archivo)
        fila.addWidget(self._boton_archivo)

        self._archivo_label = QLabel("Ningun archivo seleccionado")
        self._archivo_label.setObjectName("subtitulo")
        fila.addWidget(self._archivo_label)
        fila.addStretch(1)
        return tarjeta

    def _construir_datos(self):
        tarjeta = QFrame()
        tarjeta.setObjectName("tarjeta")
        grilla = QGridLayout(tarjeta)
        grilla.setContentsMargins(16, 12, 16, 12)
        grilla.setHorizontalSpacing(10)
        grilla.setVerticalSpacing(8)

        grilla.addWidget(self._etiqueta("Proveedor:"), 0, 0)
        self._proveedor = QComboBox()
        self._proveedor.setEditable(True)
        self._proveedor.setMinimumWidth(220)
        grilla.addWidget(self._proveedor, 0, 1)

        grilla.addWidget(self._etiqueta("Fecha lista (AAAA-MM-DD):"), 0, 2)
        self._fecha = QLineEdit(date.today().isoformat())
        self._fecha.setMaximumWidth(160)
        grilla.addWidget(self._fecha, 0, 3)

        grilla.addWidget(self._etiqueta("Margen (%):"), 1, 0)
        self._margen = QLineEdit()
        self._margen.setMaximumWidth(120)
        self._margen.setPlaceholderText("60")
        grilla.addWidget(self._margen, 1, 1)

        grilla.setColumnStretch(4, 1)
        return tarjeta

    @staticmethod
    def _etiqueta(texto):
        etiqueta = QLabel(texto)
        etiqueta.setObjectName("subtitulo")
        return etiqueta

    def _cargar_inicial(self):
        if self._list_service is not None:
            try:
                self._proveedor.addItems(self._list_service.get_suppliers())
            except Exception:  # noqa: BLE001 - sin proveedores no se bloquea
                pass
        self._margen.setText("60")
        self._cargar_listas()

    def _seleccionar_archivo(self):
        ruta, _ = QFileDialog.getOpenFileName(
            self,
            "Seleccionar lista de precios",
            "",
            "Planillas (*.xlsx *.xls)",
        )
        if ruta:
            self.cargar_archivo(ruta)

    def cargar_archivo(self, ruta):
        """Lee y parsea el archivo en un hilo, sin bloquear la interfaz."""
        if self._hilo is not None:
            return
        self._ruta = ruta
        self._archivo_label.setText(ruta.split("/")[-1])
        trabajador = _TrabajoLectura(ruta)
        trabajador.terminado.connect(self._archivo_leido)
        trabajador.fallo.connect(self._archivo_fallo)
        self._lanzar(trabajador, "Leyendo archivo")

    def _archivo_leido(self, productos):
        self._preview = list(productos)
        self._mostrar_resumen()
        self._boton_importar.setEnabled(bool(self._preview))

    def _archivo_fallo(self, mensaje):
        QMessageBox.critical(self, "Error", f"No se pudo leer el archivo:\n{mensaje}")

    def _mostrar_resumen(self):
        if not self._preview:
            self._resumen.setText(
                "No se encontraron productos validos en el archivo."
            )
            return

        precios = [p["supplier_price"] for p in self._preview]
        total = len(precios)
        promedio = sum(precios) / total
        ejemplos = "\n".join(
            f"  - $ {p['supplier_price']:>10,.2f}  |  {p['name']}"
            for p in self._preview[:3]
        )
        nombre = self._ruta.split("/")[-1]
        self._resumen.setText(
            f"Archivo: {nombre}\n"
            f"Productos encontrados: {total}\n"
            f"Rango de precios: $ {min(precios):,.2f} a $ {max(precios):,.2f}\n"
            f"Precio promedio: $ {promedio:,.2f}\n\n"
            f"Ejemplos:\n{ejemplos}\n"
            f"{'  ...' if total > 3 else ''}"
        )

    def _margen_valor(self):
        try:
            return Decimal(self._margen.text().replace(",", ".").strip())
        except (InvalidOperation, ValueError):
            return Decimal("60")

    def _importar(self):
        if self._hilo is not None:
            return
        proveedor = self._proveedor.currentText().strip()
        if not proveedor:
            QMessageBox.warning(self, "Advertencia", "Ingrese el nombre del proveedor.")
            return
        try:
            fecha = date.fromisoformat(self._fecha.text().strip())
        except ValueError:
            QMessageBox.warning(
                self, "Advertencia", "Ingrese una fecha valida (AAAA-MM-DD)."
            )
            return
        if not self._preview:
            QMessageBox.warning(self, "Advertencia", "No hay datos para importar.")
            return
        if self._list_service is None:
            return

        usd = (
            self._settings_service.get_usd_rate()
            if self._settings_service is not None
            else Decimal("1500")
        )
        trabajador = _TrabajoImportacion(
            self._list_service,
            self._preview,
            proveedor,
            fecha,
            usd,
            self._margen_valor(),
            self._ruta.split("/")[-1],
        )
        trabajador.progreso.connect(self._actualizar_progreso)
        trabajador.terminado.connect(lambda r: self._importacion_fin(r, proveedor, fecha))
        trabajador.fallo.connect(
            lambda e: QMessageBox.critical(self, "Error", str(e))
        )
        self._lanzar(trabajador, "Importando productos")

    def _actualizar_progreso(self, hecho, total):
        if total > 0:
            self._barra.setMaximum(total)
            self._barra.setValue(hecho)

    def _importacion_fin(self, resultado, proveedor, fecha):
        QMessageBox.information(
            self,
            "Importacion completada",
            f"Proveedor: {proveedor}\n"
            f"Fecha lista: {fecha}\n\n"
            f" Nuevos: {resultado['imported']}\n"
            f" Actualizados: {resultado['updated']}\n"
            f" Saltados: {resultado['skipped']}\n"
            f" Total procesados: {sum(resultado.values())}",
        )
        self._preview = []
        self._ruta = ""
        self._archivo_label.setText("Ningun archivo seleccionado")
        self._resumen.setText("Seleccione un archivo Excel para comenzar")
        self._boton_importar.setEnabled(False)
        self._cargar_listas()

    def _lanzar(self, trabajador, texto):
        self._barra.setVisible(True)
        self._barra.setRange(0, 0)
        self._barra.setFormat(texto)
        self._hilo = QThread(self)
        self._trabajador = trabajador
        trabajador.moveToThread(self._hilo)
        self._hilo.started.connect(trabajador.ejecutar)
        trabajador.terminado.connect(self._hilo.quit)
        trabajador.fallo.connect(self._hilo.quit)
        self._hilo.finished.connect(self._trabajo_fin)
        self._hilo.start()

    def _trabajo_fin(self):
        self._hilo = None
        self._trabajador = None
        self._barra.setVisible(False)
        self._barra.setRange(0, 100)
        self._barra.setValue(0)
