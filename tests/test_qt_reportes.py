"""Prueba la pantalla Reportes de la interfaz PySide6."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from src.presentation.qt_main_window import VentanaPrincipal
from src.presentation.qt_reports_view import PantallaReportes


class ReportServiceFalso:
    def __init__(self, net_profit=Decimal("500.00")):
        self.consultas = []
        self._net_profit = net_profit

    def get_monthly_report(self, year, month):
        self.consultas.append((year, month))
        return SimpleNamespace(
            year=year,
            month=month,
            gross_revenue=Decimal("2000.00"),
            cost_of_goods=Decimal("800.00"),
            total_expenses=Decimal("700.00"),
            net_profit=self._net_profit,
        )


@pytest.fixture(scope="module")
def app():
    aplicacion = QApplication.instance() or QApplication([])
    yield aplicacion


def test_autogenera_el_mes_actual(app):
    servicio = ReportServiceFalso()
    vista = PantallaReportes({"report_service": servicio})

    ahora = datetime.now()
    assert servicio.consultas == [(ahora.year, ahora.month)]
    assert vista._ingresos.text() == "$ 2,000.00"
    assert vista._costos.text() == "$ 800.00"
    assert vista._gastos.text() == "$ 700.00"
    assert vista._ganancia.text() == "$ 500.00"
    assert vista._ganancia.objectName() == "montoExito"
    assert vista._tabla.model().rowCount() == 4


def test_generar_por_mes_y_anio_con_ganancia_negativa(app):
    servicio = ReportServiceFalso(net_profit=Decimal("-500.00"))
    vista = PantallaReportes({"report_service": servicio})

    vista._mes.setCurrentText("Enero")
    vista._anio.setCurrentText("2025")
    vista._generar()

    assert servicio.consultas[-1] == (2025, 1)
    assert vista._titulo_reporte.text() == "Reporte de Enero 2025"
    assert "-500.00" in vista._ganancia.text()
    assert vista._ganancia.objectName() == "montoError"
    assert vista._modelo.item(3, 0).text() == "Ganancia Neta"
    assert "-500.00" in vista._modelo.item(3, 1).text()


def test_ventana_principal_crea_pantalla_reportes_real(app):
    ventana = VentanaPrincipal({"report_service": ReportServiceFalso()})
    ventana.show()
    QTest.qWait(500)

    assert isinstance(ventana._creadas["reportes"], PantallaReportes)
    ventana.close()
