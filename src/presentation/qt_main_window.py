"""Ventana principal de la interfaz PySide6.

Barra lateral izquierda colapsable que se superpone al contenido y carga
de pantallas por etapas:

1. Antes de mostrar la ventana solo existe Registrar Venta.
2. Con la ventana visible, y de a una, se crean Productos, Reportes,
   Registrar Gasto y Faltantes (QTimer.singleShot, sin bloquear).
3. Historial de ventas, Cargar Lista, Crear Boleta y Comparar Proveedores
   se crean la primera vez que se entra a la pestana.

Toda pantalla creada se reutiliza; nunca se vuelve a crear.
"""

from pathlib import Path

from PySide6.QtCore import (
    Property,
    QEasingCurve,
    QPropertyAnimation,
    QSize,
    QTimer,
    Signal,
)
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from src.presentation.qt_brand_header import CabeceraPagina
from src.presentation.qt_boleta_view import PantallaCrearBoleta
from src.presentation.qt_compare_markets_view import PantallaCompararMercados
from src.presentation.qt_expense_view import PantallaRegistrarGasto
from src.presentation.qt_load_list_view import PantallaCargarLista
from src.presentation.qt_missing_view import PantallaFaltantes
from src.presentation.qt_products_view import PantallaProductos
from src.presentation.qt_register_sale_view import PantallaRegistrarVenta
from src.presentation.qt_reports_view import PantallaReportes
from src.presentation.qt_sales_history_view import PantallaHistorialVentas
from src.presentation.qt_theme import aplicar_tema

RUTA_ICONOS = Path(__file__).with_name("recursos") / "iconos"

# clave: (titulo visible, icono SVG)
PANTALLAS = {
    "venta": ("Registrar Venta", "venta.svg"),
    "productos": ("Productos", "productos.svg"),
    "faltantes": ("Faltantes", "faltantes.svg"),
    "reportes": ("Reportes", "reportes.svg"),
    "gasto": ("Registrar Gasto", "gasto.svg"),
    "historial": ("Historial de ventas", "historial.svg"),
    "cargar": ("Cargar Lista", "cargar.svg"),
    "boleta": ("Crear Boleta", "boleta.svg"),
    "mercados": ("Comparar Proveedores", "mercados.svg"),
}

# Orden de la barra lateral: las pestanas mas usadas arriba.
ORDEN_LATERAL = [
    "venta",
    "productos",
    "faltantes",
    "reportes",
    "gasto",
    "historial",
    "cargar",
    "boleta",
    "mercados",
]

# Orden de creacion en segundo plano, una por vez, con la ventana ya visible.
CREACION_FONDO = ["productos", "reportes", "gasto", "faltantes"]


class PantallaPlaceholder(QWidget):
    """Pantalla provisoria hasta migrar la vista real del issue correspondiente."""

    def __init__(self, titulo, parent=None):
        super().__init__(parent)
        self.setObjectName("fondo")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(16)

        etiqueta = QLabel(titulo)
        etiqueta.setObjectName("tituloPantalla")
        layout.addWidget(etiqueta)

        tarjeta = QFrame()
        tarjeta.setObjectName("tarjeta")
        interior = QVBoxLayout(tarjeta)
        interior.setContentsMargins(24, 24, 24, 24)
        interior.setSpacing(8)
        mensaje = QLabel("Pantalla en migración a PySide6.")
        mensaje.setObjectName("subtitulo")
        interior.addWidget(mensaje)
        layout.addWidget(tarjeta)

        layout.addStretch(1)


class BarraLateral(QFrame):
    """Barra de navegacion angosta por defecto que se expande al pasar el mouse.

    Desplaza el contenido (va en layout, no superpuesta). La expansion usa
    un delay para no parpadear al cruzar el mouse sobre los iconos.
    """

    pantalla_elegida = Signal(str)
    tema_alternado = Signal()
    configuracion_pedida = Signal()

    ANCHO_ANGOSTO = 64
    ANCHO_EXPANDIDO = 220
    DEMORA_EXPANDIR_MS = 120
    DEMORA_COLAPSAR_MS = 200

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("barraLateral")

        self._ancho = self.ANCHO_ANGOSTO
        self._botones = {}
        self._textos = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 12, 8, 12)
        layout.setSpacing(4)

        for clave in ORDEN_LATERAL:
            titulo, icono = PANTALLAS[clave]
            boton = self._crear_boton(titulo, icono)
            boton.setCheckable(True)
            boton.setAutoExclusive(True)
            boton.clicked.connect(
                lambda _=False, c=clave: self.pantalla_elegida.emit(c)
            )
            self._botones[clave] = boton
            layout.addWidget(boton)

        layout.addStretch(1)

        self._boton_tema = self._crear_boton("Cambiar tema claro/oscuro", "tema.svg")
        self._boton_tema.clicked.connect(self.tema_alternado.emit)
        layout.addWidget(self._boton_tema)

        self._boton_config = self._crear_boton("Configuración", "configuracion.svg")
        self._boton_config.clicked.connect(self.configuracion_pedida.emit)
        layout.addWidget(self._boton_config)

        self._animacion = QPropertyAnimation(self, b"ancho", self)
        self._animacion.setDuration(160)
        self._animacion.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.setFixedWidth(self.ANCHO_ANGOSTO)

        self._timer_expandir = QTimer(self)
        self._timer_expandir.setSingleShot(True)
        self._timer_expandir.setInterval(self.DEMORA_EXPANDIR_MS)
        self._timer_expandir.timeout.connect(self._expandir)

        self._timer_colapsar = QTimer(self)
        self._timer_colapsar.setSingleShot(True)
        self._timer_colapsar.setInterval(self.DEMORA_COLAPSAR_MS)
        self._timer_colapsar.timeout.connect(self._colapsar)

    def _crear_boton(self, titulo, icono):
        boton = QPushButton(self)
        boton.setObjectName("botonLateral")
        boton.setIcon(QIcon(str(RUTA_ICONOS / icono)))
        boton.setIconSize(QSize(22, 22))
        boton.setToolTip(titulo)
        boton.setText("")
        self._textos[boton] = titulo
        return boton

    def marcar(self, clave):
        """Resalta la pestana activa (en modo angosto queda resaltada en azul)."""
        boton = self._botones.get(clave)
        if boton is not None:
            boton.setChecked(True)

    def _leer_ancho(self):
        return self._ancho

    def _escribir_ancho(self, valor):
        self._ancho = int(valor)
        self.setFixedWidth(self._ancho)
        mostrar_texto = self._ancho >= self.ANCHO_EXPANDIDO - 8
        for boton, texto in self._textos.items():
            boton.setText(texto if mostrar_texto else "")

    ancho = Property(int, _leer_ancho, _escribir_ancho)

    def _animar(self, destino):
        if self._ancho == destino:
            return
        self._animacion.stop()
        self._animacion.setStartValue(self._ancho)
        self._animacion.setEndValue(destino)
        self._animacion.start()

    def _expandir(self):
        self._animar(self.ANCHO_EXPANDIDO)

    def _colapsar(self):
        self._animar(self.ANCHO_ANGOSTO)

    def enterEvent(self, evento):
        self._timer_colapsar.stop()
        self._timer_expandir.start()
        super().enterEvent(evento)

    def leaveEvent(self, evento):
        self._timer_expandir.stop()
        self._timer_colapsar.start()
        super().leaveEvent(evento)


class VentanaPrincipal(QMainWindow):
    """Ventana principal con barra lateral que desplaza el contenido."""

    def __init__(self, servicios=None, oscuro=True, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Ferretería Alvear Bulón Fer")

        self._servicios = servicios or {}
        self._oscuro = oscuro
        self._creadas = {}
        self._fondo_pendiente = list(CREACION_FONDO)
        self._fondo_iniciado = False

        central = QWidget(self)
        central.setObjectName("fondo")
        self.setCentralWidget(central)

        raiz = QHBoxLayout(central)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)

        self._barra = BarraLateral(central)
        self._barra.pantalla_elegida.connect(self.ir_a)
        self._barra.tema_alternado.connect(self.alternar_tema)
        self._barra.configuracion_pedida.connect(self.abrir_configuracion)
        raiz.addWidget(self._barra)

        contenido = QWidget(central)
        contenido_layout = QVBoxLayout(contenido)
        contenido_layout.setContentsMargins(0, 0, 0, 0)
        contenido_layout.setSpacing(0)
        self._cabecera = CabeceraPagina("", contenido)
        contenido_layout.addWidget(self._cabecera)

        self._paginas = QStackedWidget(contenido)
        contenido_layout.addWidget(self._paginas, 1)
        raiz.addWidget(contenido, 1)

        # Unica pantalla que existe antes de mostrar la ventana.
        self._crear_pantalla("venta")
        self.ir_a("venta")

        self.setMinimumSize(1024, 700)
        self.resize(1280, 800)

    def _crear_pantalla(self, clave):
        """Crea la pantalla una sola vez y devuelve la instancia guardada."""
        existente = self._creadas.get(clave)
        if existente is not None:
            return existente
        if clave == "venta":
            pantalla = PantallaRegistrarVenta(self._servicios)
        elif clave == "productos":
            pantalla = PantallaProductos(self._servicios)
        elif clave == "gasto":
            pantalla = PantallaRegistrarGasto(self._servicios)
        elif clave == "reportes":
            pantalla = PantallaReportes(self._servicios)
        elif clave == "faltantes":
            pantalla = PantallaFaltantes(self._servicios)
        elif clave == "cargar":
            pantalla = PantallaCargarLista(self._servicios)
        elif clave == "historial":
            pantalla = PantallaHistorialVentas(self._servicios)
        elif clave == "boleta":
            pantalla = PantallaCrearBoleta(self._servicios)
        elif clave == "mercados":
            pantalla = PantallaCompararMercados(self._servicios)
        else:
            pantalla = PantallaPlaceholder(PANTALLAS[clave][0])
        self._creadas[clave] = pantalla
        self._paginas.addWidget(pantalla)
        return pantalla

    def ir_a(self, clave):
        """Cambia de pestana; crea la pantalla si es la primera vez."""
        pantalla = self._crear_pantalla(clave)
        self._paginas.setCurrentWidget(pantalla)
        self._barra.marcar(clave)
        titulo = PANTALLAS.get(clave, (clave, ""))[0]
        self._cabecera.set_titulo(titulo)

    def showEvent(self, evento):
        super().showEvent(evento)
        if not self._fondo_iniciado:
            self._fondo_iniciado = True
            QTimer.singleShot(50, self._crear_siguiente_de_fondo)

    def _crear_siguiente_de_fondo(self):
        """Crea una pantalla de fondo y agenda la siguiente."""
        if not self._fondo_pendiente:
            return
        self._crear_pantalla(self._fondo_pendiente.pop(0))
        QTimer.singleShot(50, self._crear_siguiente_de_fondo)

    def alternar_tema(self):
        self._oscuro = not self._oscuro
        aplicar_tema(QApplication.instance(), self._oscuro)

    def abrir_configuracion(self):
        """Abre el dialogo modal de configuracion global."""
        from src.presentation.qt_settings_dialog import DialogoConfiguracion

        dialogo = DialogoConfiguracion(
            self._servicios.get("settings_service"),
            self._servicios.get("product_service"),
            self,
        )
        dialogo.exec()


