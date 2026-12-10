"""Cabecera común: título de pestaña + logos de marca.

Se carga una sola vez y se cachea para no releer imágenes en cada pestaña.
"""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy, QWidget

RUTA_RECURSOS = Path(__file__).resolve().parents[1] / "recursos"
LOGO_PRINCIPAL = "logo.jpeg"
# logo.jpeg va primero y 25% más alto que el resto (se agranda ese, no se achican los otros).
LOGOS = (LOGO_PRINCIPAL, "otto.jpeg", "noesys.jpeg", "logoIvan.png")
ALTO_LOGO = 70
ESCALA_LOGO_PRINCIPAL = 1.25
ALTO_PRINCIPAL = round(ALTO_LOGO * ESCALA_LOGO_PRINCIPAL)
RADIO_ESQUINA = 8
MARGEN_V = 8
HUECO_MINIMO = 12


def _alto_logo(nombre):
    """Alto en px de cada logo: el principal es más alto."""
    return ALTO_PRINCIPAL if nombre == LOGO_PRINCIPAL else ALTO_LOGO

_CACHE = None
_CACHE_KEY = None


def _redondear(pixmap, radio):
    """Devuelve copia con esquinas redondeadas y fondo claro (JPEGs en modo oscuro)."""
    resultado = QPixmap(pixmap.size())
    resultado.fill(Qt.GlobalColor.transparent)
    painter = QPainter(resultado)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    ruta = QPainterPath()
    ruta.addRoundedRect(0, 0, pixmap.width(), pixmap.height(), radio, radio)
    painter.setClipPath(ruta)
    painter.fillPath(ruta, Qt.GlobalColor.white)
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
                _alto_logo(nombre), Qt.TransformationMode.SmoothTransformation
            )
            cargados.append(_redondear(escalado, RADIO_ESQUINA))
        _CACHE = tuple(cargados)
        _CACHE_KEY = key
    return _CACHE


class _ZonaLogos(QWidget):
    """Zona derecha: logos repartidos con hueco igual entre ellos."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pixmaps = _pixmaps_logo()
        self._labels = []
        self._escala = 1.0
        for pixmap in self._pixmaps:
            etiqueta = QLabel(self)
            etiqueta.setObjectName("logoCabecera")
            etiqueta.setPixmap(pixmap)
            etiqueta.setFixedSize(pixmap.size())
            self._labels.append(etiqueta)
        self.setMinimumHeight(ALTO_PRINCIPAL)

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self._reubicar()

    def _reubicar(self):
        if not self._labels:
            return
        anchos_base = [p.width() for p in self._pixmaps]
        total = sum(anchos_base)
        disponible = max(self.width(), 1)
        huecos = max(len(self._labels) - 1, 1)
        hueco = (disponible - total) / huecos
        escala = 1.0
        if hueco < HUECO_MINIMO:
            escala = max((disponible - HUECO_MINIMO * huecos) / total, 0.2)
            anchos = [int(p.width() * escala) for p in self._pixmaps]
            total = sum(anchos)
            hueco = max((disponible - total) / huecos, 0)
        else:
            anchos = anchos_base
        self._escala = escala
        x = 0.0
        alto_zona = self.height()
        for i, (etiqueta, pixmap) in enumerate(zip(self._labels, self._pixmaps)):
            ancho = anchos[i]
            alto = max(int(pixmap.height() * escala), 1)
            if abs(escala - 1.0) < 0.01:
                etiqueta.setPixmap(pixmap)
                etiqueta.setFixedSize(pixmap.size())
            else:
                etiqueta.setPixmap(
                    pixmap.scaled(
                        ancho,
                        alto,
                        Qt.AspectRatioMode.IgnoreAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
                etiqueta.setFixedSize(ancho, alto)
            y = max((alto_zona - etiqueta.height()) // 2, 0)
            etiqueta.move(int(round(x)), y)
            x += ancho + hueco

    def metricas(self):
        """Posiciones x inicio/fin de cada logo visible (para verificación)."""
        datos = []
        for etiqueta in self._labels:
            datos.append((etiqueta.x(), etiqueta.x() + etiqueta.width()))
        huecos = [datos[i + 1][0] - datos[i][1] for i in range(len(datos) - 1)]
        return {"logos": datos, "huecos": huecos, "escala": self._escala}


class CabeceraPagina(QFrame):
    """Una fila: título a la izquierda y logos a la derecha (50/50)."""

    def __init__(self, titulo="", parent=None):
        super().__init__(parent)
        self.setObjectName("cabeceraLogos")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, MARGEN_V, 0, MARGEN_V)
        layout.setSpacing(0)

        self._zona_titulo = QWidget(self)
        titulo_layout = QHBoxLayout(self._zona_titulo)
        titulo_layout.setContentsMargins(24, 0, 12, 0)
        titulo_layout.setSpacing(0)
        self._titulo = QLabel(titulo, self._zona_titulo)
        self._titulo.setObjectName("tituloPantalla")
        self._titulo.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        titulo_layout.addWidget(self._titulo)
        titulo_layout.addStretch(1)

        self._zona_logos = _ZonaLogos(self)

        layout.addWidget(self._zona_titulo, 1)
        layout.addWidget(self._zona_logos, 1)

        self.setFixedHeight(ALTO_PRINCIPAL + MARGEN_V * 2)

    def set_titulo(self, titulo):
        self._titulo.setText(titulo)

    def metricas(self):
        """Métricas de layout para verificación por script."""
        m = self._zona_logos.metricas()
        offset = self._zona_logos.x()
        logos = [(x + offset, x2 + offset) for x, x2 in m["logos"]]
        huecos = [b[0] - a[1] for a, b in zip(logos, logos[1:])]
        return {
            "ancho": self.width(),
            "alto": self.height(),
            "inicio_logos": logos[0][0] if logos else 0,
            "fin_logos": logos[-1][1] if logos else 0,
            "logos": logos,
            "huecos": huecos,
            "escala": m["escala"],
        }
