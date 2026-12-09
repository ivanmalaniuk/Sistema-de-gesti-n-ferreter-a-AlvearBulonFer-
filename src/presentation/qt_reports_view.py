"""Pantalla Reportes de la interfaz PySide6.

Resumen mensual de ventas y gastos via ReportService: cuatro tarjetas con
los indicadores y una tabla con el detalle. La vista nunca ejecuta SQL.
"""

from datetime import datetime
from decimal import Decimal

from PySide6.QtCore import Qt
from PySide6.QtGui import QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableView,
    QVBoxLayout,
    QWidget,
)

MESES = [
    "Enero",
    "Febrero",
    "Marzo",
    "Abril",
    "Mayo",
    "Junio",
    "Julio",
    "Agosto",
    "Septiembre",
    "Octubre",
    "Noviembre",
    "Diciembre",
]
ANIOS = [str(anio) for anio in range(2024, 2031)]


from src.presentation.qt_brand_header import CabeceraLogos

class PantallaReportes(QWidget):
    """Reporte financiero mensual con tarjetas y tabla."""

    def __init__(self, servicios=None, parent=None):
        super().__init__(parent)
        self._report_service = (servicios or {}).get("report_service")
        self.setObjectName("fondo")
        self._construir_ui()

        ahora = datetime.now()
        self._mes.setCurrentText(MESES[ahora.month - 1])
        self._anio.setCurrentText(str(ahora.year))
        self._generar()

    def _construir_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(14)

        titulo = QLabel("Reportes")
        titulo.setObjectName("tituloPantalla")
        layout.addWidget(titulo)
        layout.addWidget(CabeceraLogos())

        selector = QFrame()
        selector.setObjectName("tarjeta")
        fila = QHBoxLayout(selector)
        fila.setContentsMargins(16, 12, 16, 12)
        fila.setSpacing(10)

        fila.addWidget(self._etiqueta("Mes:"))
        self._mes = QComboBox()
        self._mes.addItems(MESES)
        self._mes.setMinimumWidth(150)
        fila.addWidget(self._mes)

        fila.addWidget(self._etiqueta("Año:"))
        self._anio = QComboBox()
        self._anio.addItems(ANIOS)
        self._anio.setMinimumWidth(100)
        fila.addWidget(self._anio)

        self._boton = QPushButton("Generar reporte")
        self._boton.setProperty("primario", True)
        self._boton.clicked.connect(self._generar)
        fila.addWidget(self._boton)
        fila.addStretch(1)
        layout.addWidget(selector)

        self._titulo_reporte = QLabel("")
        self._titulo_reporte.setObjectName("subtitulo")
        layout.addWidget(self._titulo_reporte)

        tarjetas = QHBoxLayout()
        tarjetas.setSpacing(12)
        self._ingresos = self._crear_tarjeta(tarjetas, "Ingresos Brutos", "montoExito")
        self._costos = self._crear_tarjeta(tarjetas, "Costo Productos", "montoTarjeta")
        self._gastos = self._crear_tarjeta(tarjetas, "Gastos Totales", "montoError")
        self._ganancia = self._crear_tarjeta(tarjetas, "Ganancia Neta", "montoPrimario")
        layout.addLayout(tarjetas)

        self._modelo = QStandardItemModel(0, 2, self)
        self._modelo.setHorizontalHeaderLabels(["Indicador", "Monto"])
        self._tabla = QTableView()
        self._tabla.setModel(self._modelo)
        self._tabla.setAlternatingRowColors(True)
        self._tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._tabla.verticalHeader().setVisible(False)
        self._tabla.horizontalHeader().setStretchLastSection(True)
        self._tabla.setColumnWidth(0, 320)
        layout.addWidget(self._tabla, 1)

    @staticmethod
    def _etiqueta(texto):
        etiqueta = QLabel(texto)
        etiqueta.setObjectName("subtitulo")
        return etiqueta

    def _crear_tarjeta(self, layout, texto, estilo_monto):
        tarjeta = QFrame()
        tarjeta.setObjectName("tarjeta")
        interior = QVBoxLayout(tarjeta)
        interior.setContentsMargins(18, 14, 18, 14)
        interior.setSpacing(6)
        interior.addWidget(self._etiqueta(texto))
        monto = QLabel("$ 0.00")
        monto.setObjectName(estilo_monto)
        interior.addWidget(monto)
        layout.addWidget(tarjeta, 1)
        return monto

    @staticmethod
    def _formato(monto):
        return f"$ {monto:,.2f}"

    def _generar(self):
        if self._report_service is None:
            return
        mes = MESES.index(self._mes.currentText()) + 1
        anio = int(self._anio.currentText())
        try:
            reporte = self._report_service.get_monthly_report(anio, mes)
        except Exception as error:  # noqa: BLE001 - se muestra al usuario
            QMessageBox.critical(self, "Error", str(error))
            return

        self._titulo_reporte.setText(
            f"Reporte de {self._mes.currentText()} {anio}"
        )
        self._ingresos.setText(self._formato(reporte.gross_revenue))
        self._costos.setText(self._formato(reporte.cost_of_goods))
        self._gastos.setText(self._formato(reporte.total_expenses))
        self._ganancia.setText(self._formato(reporte.net_profit))

        estilo = "montoExito" if reporte.net_profit >= 0 else "montoError"
        if self._ganancia.objectName() != estilo:
            self._ganancia.setObjectName(estilo)
            self._ganancia.style().unpolish(self._ganancia)
            self._ganancia.style().polish(self._ganancia)

        self._modelo.removeRows(0, self._modelo.rowCount())
        filas = [
            ("Ingresos Brutos", reporte.gross_revenue),
            ("Costo de Productos Vendidos", reporte.cost_of_goods),
            ("Gastos Totales", reporte.total_expenses),
            ("Ganancia Neta", reporte.net_profit),
        ]
        for nombre, monto in filas:
            fila = [
                QStandardItem(nombre),
                QStandardItem(self._formato(Decimal(monto))),
            ]
            fila[1].setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            self._modelo.appendRow(fila)
