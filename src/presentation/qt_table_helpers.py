"""Helpers compartidos para tablas Qt (columnas y alertas de antigüedad)."""

from datetime import date, datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QHeaderView

from src.presentation.qt_theme import colores


def _tema_oscuro():
    from PySide6.QtGui import QPalette
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        return True
    bg = app.palette().color(QPalette.ColorRole.Window)
    return bg.lightness() < 128


def es_lista_vieja(list_date, hoy=None):
    """True si la lista tiene más de 61 días. Fecha vacía/inválida => False."""
    if not list_date:
        return False
    if isinstance(list_date, str):
        try:
            list_date = datetime.strptime(list_date, "%Y-%m-%d").date()
        except ValueError:
            return False
    if not isinstance(list_date, date):
        return False
    referencia = hoy or date.today()
    return (referencia - list_date).days > 61


def color_alerta_lista(oscuro=True):
    return QColor(colores(oscuro)["rojo_alerta"])


def _marcar_fila_roja(modelo, fila, columnas, oscuro=True):
    alerta = color_alerta_lista(oscuro)
    for col in range(columnas):
        item = modelo.item(fila, col)
        if item is not None:
            item.setForeground(alerta)


def aplicar_alerta_fila(modelo, fila, list_date, columnas, oscuro=None, hoy=None):
    """Pinta la fila en rojo si la lista es vieja (>61 días)."""
    if oscuro is None:
        oscuro = _tema_oscuro()
    if es_lista_vieja(list_date, hoy=hoy):
        _marcar_fila_roja(modelo, fila, columnas, oscuro=oscuro)
        return True
    return False


def configurar_columnas_producto(tabla, anchos):
    """Aplica anchos por porcentaje/fijo. anchos: list of (mode, value).
    mode 'stretch' usa value como peso relativo; 'fixed' usa px.
    """
    header = tabla.horizontalHeader()
    header.setStretchLastSection(False)
    for i, (modo, valor) in enumerate(anchos):
        if modo == "fixed":
            header.setSectionResizeMode(i, QHeaderView.ResizeMode.Fixed)
            tabla.setColumnWidth(i, valor)
        else:
            header.setSectionResizeMode(i, QHeaderView.ResizeMode.Interactive)
            tabla.setColumnWidth(i, valor)


def _ancho_minimo_encabezado(tabla, columna, padding=24):
    """Ancho mínimo: texto completo del encabezado + padding (QFontMetrics)."""
    modelo = tabla.model()
    if modelo is None:
        return 50
    encabezado = str(modelo.headerData(columna, Qt.Orientation.Horizontal) or "")
    fm = tabla.horizontalHeader().fontMetrics()
    return fm.horizontalAdvance(encabezado) + padding


def ajustar_columnas_producto(tabla, pesos, fijos=None, columna_flex=None):
    """Reparte ancho por pesos/fijos sin cortar encabezados.

    - Ninguna columna queda más angosta que su encabezado + padding.
    - ``columna_flex`` (índice) recibe/cede el espacio sobrante/faltante.
      Si no se indica, se usa la columna con mayor peso.
    """
    fijos = fijos or {}
    modelo = tabla.model()
    if modelo is None:
        return
    columnas = modelo.columnCount()
    total = max(tabla.viewport().width(), 200)
    minimos = {i: _ancho_minimo_encabezado(tabla, i) for i in range(columnas)}

    # Ancho base por peso/fijo.
    fijo_total = sum(fijos.get(i, 0) for i in range(columnas))
    disponible = max(total - fijo_total, 0)
    peso_total = sum(pesos.get(i, 0) for i in range(columnas) if i not in fijos)
    anchos = {}
    for i in range(columnas):
        if i in fijos:
            anchos[i] = max(fijos[i], minimos[i])
        else:
            peso = pesos.get(i, 1)
            base = int(disponible * (peso / peso_total)) if peso_total else 80
            anchos[i] = max(base, minimos[i])

    # La columna flex absorbe el desvío para no cortar encabezados.
    flex = columna_flex
    if flex is None or flex not in range(columnas):
        candidatos = [i for i in range(columnas) if i not in fijos]
        flex = max(candidatos, key=lambda i: pesos.get(i, 0), default=0)

    desvio = sum(anchos.values()) - total
    if desvio != 0:
        anchos[flex] = max(anchos[flex] - desvio, minimos.get(flex, 50))

    # Si aún no entra (pantalla muy angosta), respeta mínimos y deja scroll.
    for i in range(columnas):
        tabla.setColumnWidth(i, max(anchos[i], minimos[i]))
