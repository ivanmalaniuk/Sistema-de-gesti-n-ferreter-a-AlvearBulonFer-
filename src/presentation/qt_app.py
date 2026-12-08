"""Arranque de la interfaz PySide6 (temporal, convive con la app Tkinter).

Se usa con ``python main.py --qt`` mientras dure la migracion.
"""

import sys

from PySide6.QtWidgets import QApplication

from src.presentation.qt_main_window import VentanaPrincipal
from src.presentation.qt_theme import aplicar_tema


def ejecutar(servicios) -> int:
    """Crea la aplicacion Qt, muestra la ventana y entra al bucle de eventos."""
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("Ferretería Alvear Bulón Fer")
    aplicar_tema(app, oscuro=True)
    ventana = VentanaPrincipal(servicios)
    ventana.show()
    return app.exec()
