"""Pantalla Registrar Gasto de la interfaz PySide6.

Formulario con descripcion, monto, fecha y categoria. Valida en la vista
y guarda con ExpenseService. La vista nunca ejecuta SQL.
"""

from datetime import datetime
from decimal import Decimal, InvalidOperation

from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

CATEGORIAS = ["Insumos", "Servicios", "Alquiler", "Sueldos", "Impuestos", "Otros"]


from src.presentation.qt_brand_header import CabeceraLogos

class PantallaRegistrarGasto(QWidget):
    """Registra gastos operativos con validacion y mensajes claros."""

    def __init__(self, servicios=None, parent=None):
        super().__init__(parent)
        self._expense_service = (servicios or {}).get("expense_service")
        self.setObjectName("fondo")
        self._construir_ui()

    def _construir_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(16)

        titulo = QLabel("Registrar Gasto")
        titulo.setObjectName("tituloPantalla")
        layout.addWidget(titulo)
        layout.addWidget(CabeceraLogos())

        tarjeta = QFrame()
        tarjeta.setObjectName("tarjeta")
        grilla = QGridLayout(tarjeta)
        grilla.setContentsMargins(24, 24, 24, 24)
        grilla.setHorizontalSpacing(12)
        grilla.setVerticalSpacing(12)

        grilla.addWidget(self._etiqueta("Descripción:"), 0, 0)
        self._descripcion = QLineEdit()
        grilla.addWidget(self._descripcion, 0, 1)

        grilla.addWidget(self._etiqueta("Monto ($):"), 1, 0)
        self._monto = QLineEdit()
        self._monto.setMaximumWidth(240)
        grilla.addWidget(self._monto, 1, 1)

        grilla.addWidget(self._etiqueta("Fecha (AAAA-MM-DD):"), 2, 0)
        self._fecha = QLineEdit(datetime.now().strftime("%Y-%m-%d"))
        self._fecha.setMaximumWidth(240)
        grilla.addWidget(self._fecha, 2, 1)

        grilla.addWidget(self._etiqueta("Categoría:"), 3, 0)
        self._categoria = QComboBox()
        self._categoria.addItems(CATEGORIAS)
        self._categoria.setMaximumWidth(240)
        grilla.addWidget(self._categoria, 3, 1)

        self._boton = QPushButton("Registrar gasto")
        self._boton.setProperty("primario", True)
        self._boton.clicked.connect(self._registrar)
        grilla.addWidget(self._boton, 4, 0, 1, 2)

        layout.addWidget(tarjeta)
        layout.addStretch(1)

    @staticmethod
    def _etiqueta(texto):
        etiqueta = QLabel(texto)
        etiqueta.setObjectName("subtitulo")
        return etiqueta

    def _registrar(self):
        descripcion = self._descripcion.text().strip()
        if not descripcion:
            QMessageBox.warning(self, "Advertencia", "Ingrese una descripción.")
            return

        try:
            monto = Decimal(self._monto.text().replace(",", ".").strip())
        except InvalidOperation:
            QMessageBox.warning(self, "Advertencia", "Ingrese un monto válido.")
            return
        if monto <= 0:
            QMessageBox.warning(
                self, "Advertencia", "El monto debe ser mayor a cero."
            )
            return

        try:
            fecha = datetime.strptime(self._fecha.text().strip(), "%Y-%m-%d")
        except ValueError:
            QMessageBox.warning(
                self, "Advertencia", "Ingrese una fecha válida (AAAA-MM-DD)."
            )
            return

        if self._expense_service is None:
            return
        categoria = self._categoria.currentText().strip()
        try:
            gasto = self._expense_service.record_expense(
                descripcion, monto, fecha, categoria
            )
        except ValueError as error:
            QMessageBox.critical(self, "Error", str(error))
            return

        QMessageBox.information(
            self,
            "Gasto registrado",
            f"Gasto registrado correctamente.\n"
            f"$ {gasto.amount:,.2f} — {gasto.description}",
        )
        self._descripcion.clear()
        self._monto.clear()
        self._fecha.setText(datetime.now().strftime("%Y-%m-%d"))
