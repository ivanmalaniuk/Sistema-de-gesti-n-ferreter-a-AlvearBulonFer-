"""Tema centralizado de la interfaz PySide6.

Todos los colores, la tipografia y la hoja de estilos viven aca.
Las vistas no definen colores propios: usan los objectName y las
propiedades de qt_theme.qss.
"""

from pathlib import Path
from string import Template

from PySide6.QtGui import QFont

RUTA_QSS = Path(__file__).with_name("qt_theme.qss")

# Unica tipografia de la app: la primera familia disponible gana.
FAMILIAS_TIPOGRAFIA = ["Segoe UI", "Inter", "Noto Sans", "Arial"]
TAMANIO_BASE_PX = 14

AZUL = "#2563EB"
AZUL_HOVER = "#1D4ED8"
VERDE = "#16A34A"
ROJO = "#DC2626"

OSCURO = {
    "fondo": "#0F172A",
    "superficie": "#1E293B",
    "alterna": "#172033",
    "borde": "#334155",
    "texto": "#E2E8F0",
    "texto_suave": "#94A3B8",
    "texto_secundario": "#A9B4C6",
    "primario": AZUL,
    "primario_hover": AZUL_HOVER,
    "exito": VERDE,
    "error": ROJO,
    "rojo_alerta": "#F87171",
    "barra": "#0B1220",
    "barra_borde": "#1E293B",
    "barra_hover": "#1E293B",
    "barra_texto": "#E2E8F0",
    "barra_texto_suave": "#64748B",
}

CLARO = {
    "fondo": "#F1F5F9",
    "superficie": "#FFFFFF",
    "alterna": "#F8FAFC",
    "borde": "#E2E8F0",
    "texto": "#0F172A",
    "texto_suave": "#64748B",
    "texto_secundario": "#4B5563",
    "primario": AZUL,
    "primario_hover": AZUL_HOVER,
    "exito": VERDE,
    "error": ROJO,
    "rojo_alerta": "#C62828",
    "barra": "#0B1220",
    "barra_borde": "#1E293B",
    "barra_hover": "#1E293B",
    "barra_texto": "#E2E8F0",
    "barra_texto_suave": "#64748B",
}


def colores(oscuro: bool) -> dict:
    """Devuelve la paleta del tema pedido."""
    return OSCURO if oscuro else CLARO


def hoja_de_estilos(oscuro: bool = True) -> str:
    """Devuelve la hoja de estilos con la paleta ya aplicada."""
    plantilla = Template(RUTA_QSS.read_text(encoding="utf-8"))
    return plantilla.substitute(**colores(oscuro))


def aplicar_tema(app, oscuro: bool = True) -> None:
    """Aplica tipografia y hoja de estilos a toda la aplicacion."""
    fuente = QFont()
    fuente.setFamilies(FAMILIAS_TIPOGRAFIA)
    fuente.setPixelSize(TAMANIO_BASE_PX)
    app.setFont(fuente)
    app.setStyleSheet(hoja_de_estilos(oscuro))
