"""Cabecera común con logos de proveedores/marca.

Se carga una sola vez y se cachea para no releer imágenes en cada pestaña.
"""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy

RUTA_RECURSOS = Path(__file__).resolve().parents[1] / "recursos"
LOGOS = ("otto.jpeg", "noesys.jpeg", "logo.jpeg", "logoIvan.png")
ALTO_LOGO = 44

_CACHE = None
_CACHE_KEY = None


def _pixmaps_logo():
    """Devuelve los pixmaps escalados, cargados una sola vez por proceso/GUI."""
    global _CACHE, _CACHE_KEY
    app = QPixmap()  # no-op sentinel para tipo; cache se invalida por instancia
    from PySide6.QtWidgets import QApplication
    key = id(QApplication.instance())
    if _CACHE is None or _CACHE_KEY != key:
        cargados = []
        for nombre in LOGOS:
            original = QPixmap(str(RUTA_RECURSOS / nombre))
            if original.isNull():
                continue
            cargados.append(
                original.scaledToHeight(
                    ALTO_LOGO, Qt.TransformationMode.SmoothTransformation
                )
            )
        _CACHE = tuple(cargados)
        _CACHE_KEY = key
    return _CACHE


class CabeceraLogos(QFrame):
    """Barra superior con logos, visible en todas las pestañas."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("cabeceraLogos")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(18)

        for pixmap in _pixmaps_logo():
            etiqueta = QLabel(self)
            etiqueta.setPixmap(pixmap)
            etiqueta.setFixedSize(pixmap.size())
            layout.addWidget(etiqueta)

        layout.addStretch(1)
