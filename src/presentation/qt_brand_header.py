"""Cabecera común: título de pestaña + logos de marca.

Se carga una sola vez y se cachea para no releer imágenes en cada pestaña.
"""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy, QWidget

RUTA_RECURSOS = Path(__file__).resolve().parents[1] / "recursos"
LOGOS = ("otto.jpeg", "noesys.jpeg", "logo.jpeg", "logoIvan.png")


def ruta_recurso(nombre):
    """Resuelve ruta de recurso (compatible con PyInstaller _MEIPASS)."""
    import sys

    base = Path(getattr(sys, "_MEIPASS", RUTA_RECURSOS.parent))
    candidata = base / "src" / "recursos" / nombre
    if candidata.exists():
        return candidata
    return RUTA_RECURSOS / nombre
ALTO_LOGO = 56
RADIO_ESQUINA = 8
MARGEN_V = 8
HUECO_MINIMO = 12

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
            original = QPixmap(str(ruta_recurso(nombre)))
            if original.isNull():
                continue
            escalado = original.scaledToHeight(
                ALTO_LOGO, Qt.TransformationMode.SmoothTransformation
            )
            cargados.append(_redondear(escalado, RADIO_ESQUINA))
        _CACHE = tuple(cargados)
        _CACHE_KEY = key
    return _CACHE


class _ZonaLogos(QWidget):
    """Zona derecha: logos con hueco igual; centro de logo.jpeg en 50% del contenido."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pixmaps = _pixmaps_logo()
        self._labels = []
        self._escala = 1.0
        self._ancla_x = None  # x global objetivo para centro de logo.jpeg
        self._limite_izq = 0   # x global mínimo (no chocar con título)
        for pixmap in self._pixmaps:
            etiqueta = QLabel(self)
            etiqueta.setObjectName("logoCabecera")
            etiqueta.setPixmap(pixmap)
            etiqueta.setFixedSize(pixmap.size())
            self._labels.append(etiqueta)
        self.setMinimumHeight(ALTO_LOGO)

    def set_ancla(self, ancla_x_global, limite_izq_global):
        self._ancla_x = ancla_x_global
        self._limite_izq = limite_izq_global
        self._reubicar()

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self._reubicar()

    def _reubicar(self):
        if not self._labels:
            return
        anchos_base = [p.width() for p in self._pixmaps]
        n = len(self._labels)
        huecos_n = max(n - 1, 1)

        # Hueco base: igual entre logos, usando ancho disponible.
        disponible = max(self.width(), 1)
        total = sum(anchos_base)
        hueco = (disponible - total) / huecos_n
        escala = 1.0
        if hueco < HUECO_MINIMO:
            escala = max((disponible - HUECO_MINIMO * huecos_n) / total, 0.2)
            anchos = [int(p.width() * escala) for p in self._pixmaps]
            total = sum(anchos)
            hueco = max((disponible - total) / huecos_n, 0)
        else:
            anchos = anchos_base

        # Hueco igual entre todos los logos.
        hueco_i = max(HUECO_MINIMO, int(round(hueco)))
        huecos_lista = [hueco_i] * huecos_n

        def _xs_con_huecos(hs):
            res = []
            x = 0.0
            for i, ancho in enumerate(anchos):
                res.append(x)
                x += ancho + (hs[i] if i < len(hs) else 0)
            return res

        xs = _xs_con_huecos(huecos_lista)

        # Desplazar para que centro de logo.jpeg (índice 2) quede en ancla global.
        idx_logo = 2 if n > 2 else (n - 1)
        if self._ancla_x is not None:
            centro_actual = self.mapToGlobal(self.rect().topLeft()).x() + xs[idx_logo] + anchos[idx_logo] / 2
            delta = self._ancla_x - centro_actual
            xs = [v + delta for v in xs]

            # No chocar con título: reducir hueco (mín 12) antes de escalar.
            izq_global = self.mapToGlobal(self.rect().topLeft()).x() + xs[0]
            if izq_global < self._limite_izq:
                deficit = self._limite_izq - izq_global
                reducible = sum(max(h - HUECO_MINIMO, 0) for h in huecos_lista)
                if reducible >= deficit and huecos_n:
                    quitar = deficit
                    for i in range(huecos_n):
                        q = min(max(huecos_lista[i] - HUECO_MINIMO, 0), quitar)
                        huecos_lista[i] -= int(q)
                        quitar -= q
                    xs = _xs_con_huecos(huecos_lista)
                    centro_actual = self.mapToGlobal(self.rect().topLeft()).x() + xs[idx_logo] + anchos[idx_logo] / 2
                    delta = self._ancla_x - centro_actual
                    xs = [v + delta for v in xs]
                else:
                    hueco = HUECO_MINIMO
                    ancho_total_min = sum(p.width() for p in self._pixmaps) + HUECO_MINIMO * huecos_n
                    disponible_real = max(disponible - HUECO_MINIMO * huecos_n, 100)
                    escala = min(escala, max(disponible_real / max(sum(p.width() for p in self._pixmaps), 1), 0.2))
                    anchos = [int(p.width() * escala) for p in self._pixmaps]
                    huecos_lista = [HUECO_MINIMO] * huecos_n
                    xs = _xs_con_huecos(huecos_lista)
                    centro_actual = self.mapToGlobal(self.rect().topLeft()).x() + xs[idx_logo] + anchos[idx_logo] / 2
                    delta = self._ancla_x - centro_actual
                    xs = [v + delta for v in xs]

        self._escala = escala
        alto_zona = self.height()
        # Normalizar a enteros con hueco igual exacto.
        base = int(round(xs[0]))
        x = base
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
            etiqueta.move(x, y)
            x += etiqueta.width() + (huecos_lista[i] if i < len(huecos_lista) else 0)

    def metricas(self):
        """Posiciones x inicio/fin de cada logo visible (para verificación)."""
        datos = []
        for etiqueta in self._labels:
            datos.append((etiqueta.x(), etiqueta.x() + etiqueta.width()))
        huecos = [datos[i + 1][0] - datos[i][1] for i in range(len(datos) - 1)]
        return {"logos": datos, "huecos": huecos, "escala": self._escala}


class CabeceraPagina(QFrame):
    """Una fila: título a la izquierda y logos a la derecha (50/50).

    El centro de logo.jpeg queda en el 50% del ancho del contenido.
    """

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

        self.setFixedHeight(ALTO_LOGO + MARGEN_V * 2)

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self._actualizar_ancla_logos()

    def showEvent(self, evento):
        super().showEvent(evento)
        self._actualizar_ancla_logos()

    def _actualizar_ancla_logos(self):
        # 50% del ancho del área de contenido (esta cabecera).
        ancla = self.mapToGlobal(self.rect().topLeft()).x() + self.width() / 2
        # límite izquierdo: borde derecho del título + margen mínimo.
        limite = self._zona_titulo.mapToGlobal(self._zona_titulo.rect().topRight()).x() + HUECO_MINIMO
        self._zona_logos.set_ancla(ancla, limite)

    def set_titulo(self, titulo):
        self._titulo.setText(titulo)

    def metricas(self):
        """Métricas de layout para verificación por script."""
        m = self._zona_logos.metricas()
        offset = self._zona_logos.x()
        logos = [(x + offset, x2 + offset) for x, x2 in m["logos"]]
        huecos = [b[0] - a[1] for a, b in zip(logos, logos[1:])]
        centro_logo = None
        # logo.jpeg es índice 2 (otto,noesys,logo,logoIvan)
        if len(logos) > 2:
            centro_logo = (logos[2][0] + logos[2][1]) / 2
        return {
            "ancho": self.width(),
            "alto": self.height(),
            "centro_logo": centro_logo,
            "inicio_logos": logos[0][0] if logos else 0,
            "fin_logos": logos[-1][1] if logos else 0,
            "logos": logos,
            "huecos": huecos,
            "escala": m["escala"],
        }
