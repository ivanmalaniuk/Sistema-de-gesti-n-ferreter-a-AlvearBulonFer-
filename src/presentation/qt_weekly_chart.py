"""Gráfico semanal de ventas para el Historial (lun-sáb con barras, domingo texto).

Dibuja con QPainter (QtGui, sin dependencias extra): cada barra lun-sáb tiene el
alto del ingreso bruto (verde) y un tramo base azul con la ganancia. El domingo se
muestra como una línea de texto con su total. Montos en la barra y en el tooltip.
"""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPalette
from PySide6.QtWidgets import QApplication, QToolTip, QWidget

from src.presentation.qt_theme import colores

DIAS_CORTOS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb"]

_MARGEN_SUP = 26
_MARGEN_INF = 54
_MARGEN_X = 8


def _compacto(valor) -> str:
    """Monto corto para mostrar sobre la barra (k/millones)."""
    numero = float(valor)
    signo = "-" if numero < 0 else ""
    numero = abs(numero)
    if numero >= 1_000_000:
        return f"{signo}$ {numero / 1_000_000:.1f}M"
    if numero >= 1_000:
        return f"{signo}$ {numero / 1_000:.1f}k"
    return f"{signo}$ {numero:.0f}"


class GraficoSemanal(QWidget):
    """Barras lun-sáb (ingreso bruto + ganancia) y total del domingo."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._dias = []
        self._barras = []  # [(QRectF, dia, indice)] para el tooltip
        self.setMouseTracking(True)
        self.setMinimumHeight(150)

    def set_datos(self, dias):
        """Recibe 7 entradas con atributos `day`, `gross` y `profit`."""
        self._dias = list(dias or [])
        self.update()

    def _tema_oscuro(self):
        app = QApplication.instance()
        if app is None:
            return True
        fondo = app.palette().color(QPalette.ColorRole.Window)
        return fondo.lightness() < 128

    def paintEvent(self, _evento):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        paleta = colores(self._tema_oscuro())
        verde = QColor(paleta["exito"])
        azul = QColor(paleta["primario"])
        borde = QColor(paleta["borde"])
        texto = QColor(paleta["texto"])
        suave = QColor(paleta["texto_suave"])

        self._barras = []
        alto = self.height()
        ancho = self.width()
        if not self._dias or ancho <= 40:
            painter.setPen(suave)
            painter.drawText(
                self.rect(),
                Qt.AlignmentFlag.AlignCenter,
                "Sin ventas esta semana",
            )
            return

        area = QRectF(
            _MARGEN_X,
            _MARGEN_SUP,
            max(ancho - 2 * _MARGEN_X, 10),
            max(alto - _MARGEN_SUP - _MARGEN_INF, 10),
        )
        base_y = area.bottom()
        maximo = max((float(d.gross) for d in self._dias), default=0.0)
        maximo = max(maximo, 1.0)

        painter.setPen(borde)
        painter.drawLine(area.left(), base_y, area.right(), base_y)

        dias_barra = self._dias[:6]
        paso = area.width() / max(len(dias_barra), 1)
        ancho_barra = min(paso * 0.55, 70)
        fuente_monto = QFont(painter.font())
        fuente_monto.setPixelSize(14)
        fuente_monto.setBold(True)

        for indice, dia in enumerate(dias_barra):
            centro = area.left() + paso * indice + paso / 2
            x = centro - ancho_barra / 2
            alto_total = (float(dia.gross) / maximo) * area.height()
            rect_total = QRectF(x, base_y - alto_total, ancho_barra, alto_total)
            painter.fillRect(rect_total, verde)

            alto_ganancia = (max(float(dia.profit), 0.0) / maximo) * area.height()
            rect_ganancia = QRectF(
                x, base_y - alto_ganancia, ancho_barra, alto_ganancia
            )
            if alto_ganancia > 0:
                painter.fillRect(rect_ganancia, azul)

            # Monto del ingreso bruto encima de la barra.
            painter.setFont(fuente_monto)
            painter.setPen(texto)
            painter.drawText(
                QRectF(x - 16, base_y - alto_total - 20, ancho_barra + 32, 18),
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter,
                _compacto(dia.gross),
            )

            # Ganancia dentro del tramo base azul, si entra.
            if alto_ganancia >= 16:
                painter.setPen(QColor("#FFFFFF"))
                painter.drawText(
                    rect_ganancia,
                    Qt.AlignmentFlag.AlignCenter,
                    _compacto(dia.profit),
                )

            # Etiqueta del día.
            painter.setFont(self.font())
            painter.setPen(suave)
            painter.drawText(
                QRectF(
                    area.left() + paso * indice,
                    base_y + 4,
                    paso,
                    18,
                ),
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                DIAS_CORTOS[indice],
            )
            self._barras.append((rect_total, dia, indice))

        self._pintar_domingo(painter, area, texto, suave)

    def _pintar_domingo(self, painter, area, texto, suave):
        if len(self._dias) < 7:
            return
        domingo = self._dias[6]
        painter.setFont(self.font())
        painter.setPen(suave)
        prefijo = painter.fontMetrics().horizontalAdvance("Domingo: ")
        painter.drawText(
            QRectF(area.left(), self.height() - _MARGEN_INF + 26, area.width(), 18),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            "Domingo:",
        )
        painter.setPen(texto)
        painter.drawText(
            QRectF(
                area.left() + prefijo,
                self.height() - _MARGEN_INF + 26,
                area.width() - prefijo,
                18,
            ),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            f"$ {domingo.gross:,.2f}  ·  ganancia $ {domingo.profit:,.2f}",
        )

    def mouseMoveEvent(self, evento):
        punto = evento.position()
        for rect, dia, indice in self._barras:
            if rect.adjusted(-6, -24, 6, 6).contains(punto):
                QToolTip.showText(
                    evento.globalPosition().toPoint(),
                    f"{DIAS_CORTOS[indice]} {dia.day:%d/%m}\n"
                    f"Ingreso: $ {dia.gross:,.2f}\n"
                    f"Ganancia: $ {dia.profit:,.2f}",
                    self,
                )
                return
        QToolTip.hideText()
        super().mouseMoveEvent(evento)
