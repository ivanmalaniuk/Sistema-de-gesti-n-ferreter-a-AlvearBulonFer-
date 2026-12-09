"""Arranque de la interfaz PySide6.

Punto de entrada grafico de la aplicacion: crea la QApplication, aplica el
tema y muestra la ventana principal.
"""

import sys
import traceback

from PySide6.QtWidgets import QApplication

from src.presentation.qt_main_window import VentanaPrincipal
from src.presentation.qt_theme import aplicar_tema


def ejecutar(servicios, backup_on_close=None) -> int:
    """Crea la aplicacion Qt, muestra la ventana y entra al bucle de eventos."""
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("Ferretería Alvear Bulón Fer")
    aplicar_tema(app, oscuro=True)

    if backup_on_close is not None:
        def _ejecutar_backup():
            try:
                backup_on_close()
            except Exception:  # noqa: BLE001 - un fallo nunca impide cerrar
                traceback.print_exc()

        app.aboutToQuit.connect(_ejecutar_backup)

    ventana = VentanaPrincipal(servicios)
    ventana.show()
    return app.exec()
