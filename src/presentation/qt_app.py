"""Arranque de la interfaz PySide6.

Punto de entrada grafico de la aplicacion: crea la QApplication, aplica el
tema y muestra la ventana principal.
"""

import sys
import traceback

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from src.presentation.qt_brand_header import ruta_recurso
from src.presentation.qt_main_window import VentanaPrincipal
from src.presentation.qt_theme import aplicar_tema

ID_APP_WINDOWS = "AlvearBulonFer.Ferreteria"


def _icono_app():
    # .ico para Windows/barra de tareas (pedido explícito).
    ico = ruta_recurso("ferreterialogo.ico")
    png = ruta_recurso("ferreterialogo.png")
    icon = QIcon(str(ico))
    if icon.isNull() and png.exists():
        icon = QIcon(str(png))
    elif png.exists():
        icon.addFile(str(png))
    return icon


def _configurar_appid_windows():
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(ID_APP_WINDOWS)
    except Exception:
        pass


def ejecutar(servicios, backup_on_close=None) -> int:
    """Crea la aplicacion Qt, muestra la ventana y entra al bucle de eventos."""
    _configurar_appid_windows()
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("Ferretería Alvear Bulón Fer")
    app.setWindowIcon(_icono_app())
    aplicar_tema(app, oscuro=True)

    if backup_on_close is not None:
        def _ejecutar_backup():
            try:
                backup_on_close()
            except Exception:  # noqa: BLE001 - un fallo nunca impide cerrar
                traceback.print_exc()

        app.aboutToQuit.connect(_ejecutar_backup)

    ventana = VentanaPrincipal(servicios)
    ventana.setWindowIcon(app.windowIcon())
    ventana.resize(1280, 720)  # tamaño al restaurar (no al arrancar)
    ventana.setMinimumSize(1000, 600)
    ventana.showMaximized()
    return app.exec()
