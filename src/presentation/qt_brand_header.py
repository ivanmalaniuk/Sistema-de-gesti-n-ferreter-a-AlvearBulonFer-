"""Cabecera común: título de pestaña + logos de marca.

Se carga una sola vez y se cachea para no releer imágenes en cada pestaña.
"""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QFrame, QLabel, QSizePolicy

RUTA_RECURSOS = Path(__file__).resolve().parents[1] / "recursos"
# Orden pedido: logo.jpeg centrado, resto a la derecha.
LOGOS = ("logo.jpeg", "otto.jpeg", "noesys.jpeg", "logoIvan.png")
ALTO_LOGO = 56
ALTO_LOGO_CENTRAL = 84  # logo.jpeg más grande que el resto
RADIO_ESQUINA = 8
MARGEN_V = 8
HUECO_MINIMO = 12
HUECO_LOGOS = 24
MARGEN_DERECHO = 16

_CACHE = None
_CACHE_KEY = None


def ruta_recurso(nombre):
    """Resuelve ruta de recurso (compatible con PyInstaller _MEIPASS)."""
    import sys

    base = Path(getattr(sys, "_MEIPASS", RUTA_RECURSOS.parent))
    candidata = base / "src" / "recursos" / nombre
    if candidata.exists():
        return candidata
    return RUTA_RECURSOS / nombre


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
            original = QPixmap(str(ruta_recurso(nombre)))
            if original.isNull():
                continue
            alto = ALTO_LOGO_CENTRAL if nombre == "logo.jpeg" else ALTO_LOGO
            escalado = original.scaledToHeight(
                alto, Qt.TransformationMode.SmoothTransformation
            )
            cargados.append(_redondear(escalado, RADIO_ESQUINA))
        _CACHE = tuple(cargados)
        _CACHE_KEY = key
    return _CACHE


class CabeceraPagina(QFrame):
    """Una fila: título a la izquierda y logos. logo.jpeg centrado al 50%."""

    def __init__(self, titulo="", parent=None):
        super().__init__(parent)
        self.setObjectName("cabeceraLogos")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self._pixmaps = _pixmaps_logo()
        self._labels = []
        self._escala = 1.0
        for pixmap in self._pixmaps:
            etiqueta = QLabel(self)
            etiqueta.setObjectName("logoCabecera")
            etiqueta.setPixmap(pixmap)
            etiqueta.setFixedSize(pixmap.size())
            self._labels.append(etiqueta)

        self._titulo = QLabel(titulo, self)
        self._titulo.setObjectName("tituloPantalla")
        self._titulo.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)

        self.setFixedHeight(ALTO_LOGO_CENTRAL + MARGEN_V * 2)

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self._titulo.adjustSize()
        alto_t = self._titulo.sizeHint().height()
        self._titulo.move(24, max((self.height() - alto_t) // 2, 0))
        self._reubicar_logos()

    def showEvent(self, evento):
        super().showEvent(evento)
        self._titulo.adjustSize()
        self._reubicar_logos()

    def _reubicar_logos(self):
        if not self._labels:
            return
        anchos_base = [p.width() for p in self._pixmaps]
        n = len(self._labels)
        huecos = max(n - 1, 1)
        hueco = HUECO_LOGOS

        # Escalar solo si no entra (dejando margen derecho).
        total = sum(anchos_base) + hueco * huecos
        ancho_util = max(self.width() - MARGEN_DERECHO, 1)
        escala = 1.0
        if total > ancho_util:
            hueco = HUECO_MINIMO
            total = sum(anchos_base) + hueco * huecos
            escala = min(1.0, max((ancho_util - hueco * huecos) / max(sum(anchos_base), 1), 0.2))
        anchos = [max(int(w * escala), 1) for w in anchos_base]
        self._escala = escala

        # logo.jpeg primero, centrado al 50% horizontal de la cabecera.
        idx_logo = 0
        centro_objetivo = self.width() / 2
        x_logo = centro_objetivo - anchos[idx_logo] / 2
        xs = [0.0] * n
        xs[idx_logo] = x_logo
        # Resto a la derecha, mismo hueco.
        x = x_logo + anchos[idx_logo] + hueco
        for i in range(n):
            if i == idx_logo:
                continue
            xs[i] = x
            x += anchos[i] + hueco

        # No tocar borde derecho: compactar hueco/escala si hace falta.
        der = xs[-1] + anchos[-1]
        limite_der = self.width() - MARGEN_DERECHO
        if der > limite_der:
            exceso = der - limite_der
            # Primero reducir hueco.
            reducible = max((hueco - HUECO_MINIMO) * huecos, 0)
            if reducible > 0:
                hueco2 = max(HUECO_MINIMO, hueco - exceso / huecos)
                x = x_logo + anchos[idx_logo] + hueco2
                for i in range(n):
                    if i == idx_logo:
                        continue
                    xs[i] = x
                    x += anchos[i] + hueco2
                der = xs[-1] + anchos[-1]
                exceso = max(der - limite_der, 0)
                hueco = hueco2
            if exceso > 0:
                # Escalar manteniendo logo centrado.
                ancho_der = (xs[-1] + anchos[-1]) - x_logo
                escala2 = max((ancho_der - exceso) / max(ancho_der, 1), 0.2)
                anchos = [max(int(w * escala2), 1) for w in anchos]
                self._escala = escala * escala2
                x_logo = centro_objetivo - anchos[idx_logo] / 2
                xs[idx_logo] = x_logo
                x = x_logo + anchos[idx_logo] + hueco
                for i in range(n):
                    if i == idx_logo:
                        continue
                    xs[i] = x
                    x += anchos[i] + hueco

        # Evitar tapar título (solo si choca): prioridad mantener centrado pedido.
        limite_izq = self._titulo.geometry().right() + HUECO_MINIMO
        if xs and xs[idx_logo] < limite_izq:
            xs = [v + (limite_izq - xs[idx_logo]) for v in xs]

        # Si el corrimiento empuja el grupo fuera del margen derecho, achicarlo.
        der = xs[-1] + anchos[-1]
        if der > limite_der:
            disponible = max(limite_der - xs[0] - hueco * huecos, 1)
            escala3 = min(1.0, disponible / max(sum(anchos), 1))
            anchos = [max(int(w * escala3), 1) for w in anchos]
            self._escala = self._escala * escala3
            x = xs[0]
            for i in range(n):
                xs[i] = x
                x += anchos[i] + hueco

        alto_zona = self.height()
        for i, (etiqueta, pixmap) in enumerate(zip(self._labels, self._pixmaps)):
            ancho = anchos[i]
            alto = max(int(pixmap.height() * escala), 1)
            if abs(self._escala - 1.0) < 0.01:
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
            etiqueta.move(int(round(xs[i])), y)

    def set_titulo(self, titulo):
        self._titulo.setText(titulo)
        self._titulo.adjustSize()
        self._reubicar_logos()

    def metricas(self):
        """Métricas de layout para verificación por script."""
        datos = []
        for etiqueta in self._labels:
            datos.append((etiqueta.x(), etiqueta.x() + etiqueta.width()))
        huecos = [datos[i + 1][0] - datos[i][1] for i in range(len(datos) - 1)]
        centro_logo = None
        # logo.jpeg es el primero
        if datos:
            centro_logo = (datos[0][0] + datos[0][1]) / 2
        return {
            "ancho": self.width(),
            "alto": self.height(),
            "centro_logo": centro_logo,
            "inicio_logos": datos[0][0] if datos else 0,
            "fin_logos": datos[-1][1] if datos else 0,
            "logos": datos,
            "huecos": huecos,
            "escala": self._escala,
        }
