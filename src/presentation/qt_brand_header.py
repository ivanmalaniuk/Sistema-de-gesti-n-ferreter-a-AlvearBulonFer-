"""Cabecera común con logos de proveedores/marca.

Se carga una sola vez y se cachea para no releer imágenes en cada pestaña.
"""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy

RUTA_RECURSOS = Path(__file__).resolve().parents[1] / "recursos"
LOGOS = ("otto.jpeg", "noesys.jpeg", "logo.jpeg", "logoIvan.png")
ALTO_LOGO = 44
RADIO_ESQUINA = 8

_CACHE = None
_CACHE_KEY = None


def _redondear(pixmap, radio):
    """Devuelve una copia del pixmap con esquinas redondeadas."""
    resultado = QPixmap(pixmap.size())
    resultado.fill(Qt.GlobalColor.transparent)
    painter = QPainter(resultado)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    ruta = QPainterPath()
    ruta.addRoundedRect(0, 0, pixmap.width(), pixmap.height(), radio, radio)
    painter.setClipPath(ruta)
    painter.drawPixmap(0, 0, pixmap)
    painter.end()
    return resultado


def _pixmaps_logo():
    """Devuelve los pixmaps escalados, cargados una sola vez por proceso/GUI."""
    global _CACHE, _CACHE_KEY
    from PySide6.QtWidgets import QApplication

    key = id(QApplication.instance())
    if _CACHE is None or _CACHE_KEY != key:
        cargados = []
        for nombre in LOGOS:
            original = QPixmap(str(RUTA_RECURSOS / nombre))
            if original.isNull():
                continue
            escalado = original.scaledToHeight(
                ALTO_LOGO, Qt.TransformationMode.SmoothTransformation
            )
            cargados.append(_redondear(escalado, RADIO_ESQUINA))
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
        layout.setContentsMargins(24, 8, 24, 4)
        layout.setSpacing(0)

        pixmaps = _pixmaps_logo()
        for i, pixmap in enumerate(pixmaps):
            if i > 0:
                layout.addStretch(1)
            etiqueta = QLabel(self)
            etiqueta.setObjectName("logoCabecera")
            etiqueta.setPixmap(pixmap)
            etiqueta.setFixedSize(pixmap.size())
            layout.addWidget(etiqueta)
