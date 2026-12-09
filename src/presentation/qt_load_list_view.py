"""Pantalla Cargar Lista de Precios de la interfaz PySide6.

Lee un archivo XLSX/XLS (formato simple o FGP) en un hilo con progreso y lo
importa con ListService, sin bloquear la interfaz. openpyxl y xlrd se importan
solo al leer el archivo. La vista nunca ejecuta SQL.
"""

from datetime import date
from decimal import Decimal, InvalidOperation

from PySide6.QtCore import QObject, QThread, Signal
from PySide6.QtWidgets import (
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
    QVBoxLayout,
    QWidget,
)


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


from src.presentation.qt_brand_header import CabeceraLogos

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
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(14)

        titulo = QLabel("Cargar Lista de Precios")
        titulo.setObjectName("tituloPantalla")
        layout.addWidget(titulo)
        layout.addWidget(CabeceraLogos())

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
        layout.addStretch(1)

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

        grilla.addWidget(self._etiqueta("Recargo (%):"), 1, 0)
        self._margen = QLineEdit()
        self._margen.setMaximumWidth(120)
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
        margen = None
        if self._settings_service is not None:
            try:
                margen = self._settings_service.get_profit_margin() - 100
            except Exception:  # noqa: BLE001 - se usa el valor por defecto
                margen = None
        self._margen.setText(str(margen if margen is not None else 60))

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
            return Decimal(self._margen.text().strip()) + 100
        except (InvalidOperation, ValueError):
            if self._settings_service is not None:
                return self._settings_service.get_profit_margin()
            return Decimal("160")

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
