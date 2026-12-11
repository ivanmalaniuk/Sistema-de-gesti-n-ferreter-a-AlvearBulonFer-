"""Prueba la pantalla Cargar Lista de Precios de la interfaz PySide6."""

import os
import subprocess
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from datetime import date
from decimal import Decimal

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from src.domain.entities import UploadedList
from src.presentation.qt_load_list_view import (
    PantallaCargarLista,
    parsear_filas,
)


class ListServiceFalso:
    def __init__(self):
        self.importados = []
        self.listas = []
        self.eliminadas = []

    def get_suppliers(self):
        return ["Proveedor A"]

    def get_uploaded_lists(self):
        return list(self.listas)

    def delete_uploaded_list(self, list_id):
        self.eliminadas.append(list_id)
        self.listas = [lista for lista in self.listas if lista.id != list_id]
        return 7

    def import_from_xls_rows(
        self,
        rows,
        supplier,
        list_date,
        usd_rate,
        profit_margin,
        filename="",
        progress=None,
    ):
        self.importados.append(
            (rows, supplier, list_date, usd_rate, profit_margin, filename)
        )
        for i in range(1, len(rows) + 1):
            if progress:
                progress(i, len(rows))
        return {"imported": len(rows), "updated": 0, "skipped": 0}


class SettingsServiceFalso:
    def get_profit_margin(self):
        return Decimal("160")

    def get_usd_rate(self):
        return Decimal("1500")


@pytest.fixture(scope="module")
def app():
    aplicacion = QApplication.instance() or QApplication([])
    yield aplicacion


@pytest.fixture
def servicios():
    return {
        "list_service": ListServiceFalso(),
        "settings_service": SettingsServiceFalso(),
    }


def _esperar(condicion, timeout_ms=3000):
    esperado = 0
    while not condicion() and esperado < timeout_ms:
        QTest.qWait(25)
        esperado += 25
    assert condicion()


def test_parsea_formato_simple_con_encabezado():
    filas = [
        ("Nombre", "Categoria", "Precio"),
        ("Martillo", "Herramientas", "100"),
        ("Clavo", "Ferreteria", "50"),
        ("Total", "", "150"),
    ]
    productos = parsear_filas(filas)

    assert [p["name"] for p in productos] == [
        "Herramientas - Martillo",
        "Ferreteria - Clavo",
    ]
    assert productos[0]["supplier_price"] == Decimal("100")
    assert productos[0]["category"] == "Herramientas"


def test_parsea_formato_fgp_columna_con_iva():
    filas = [
        ("Informe de precios",),
        tuple(),
        (
            "Codigo",
            "Detalle",
            "Descripcion",
            "Precio lista",
            "IVA %",
            "Precio con IVA",
        ),
        ("C1", "Tornillos", "Tornillo 3/8", "10", "21", "12.1"),
        ("C2", "Clavos", "Clavo 2 pulg", "5", "21", "6.05"),
    ]
    productos = parsear_filas(filas)

    assert productos[0]["name"] == "Tornillos - Tornillo 3/8"
    assert productos[0]["supplier_price"] == Decimal("12.1")
    assert productos[0]["code"] == "C1"
    assert len(productos) == 2


def test_lee_xlsx_en_hilo_e_importa(app, servicios, monkeypatch, tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    ruta = tmp_path / "lista.xlsx"
    libro = openpyxl.Workbook()
    hoja = libro.active
    hoja.append(["Nombre", "Categoria", "Precio"])
    hoja.append(["Martillo", "Herramientas", 100])
    hoja.append(["Clavo", "Ferreteria", 50])
    libro.save(ruta)

    vista = PantallaCargarLista(servicios)
    servicio = servicios["list_service"]

    vista.cargar_archivo(str(ruta))
    _esperar(lambda: vista._hilo is None and bool(vista._preview))

    assert [p["name"] for p in vista._preview] == [
        "Herramientas - Martillo",
        "Ferreteria - Clavo",
    ]
    assert "Productos encontrados: 2" in vista._resumen.text()
    assert vista._boton_importar.isEnabled()

    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    vista._proveedor.setCurrentText("Proveedor X")
    vista._fecha.setText("2026-12-07")
    vista._importar()
    _esperar(lambda: bool(servicio.importados))
    _esperar(lambda: vista._hilo is None)

    filas, proveedor, fecha, usd, margen, archivo = servicio.importados[0]
    assert proveedor == "Proveedor X"
    assert fecha == date(2026, 12, 7)
    assert usd == Decimal("1500")
    assert margen == Decimal("60")
    assert archivo == "lista.xlsx"
    assert [p["name"] for p in filas] == [
        "Herramientas - Martillo",
        "Ferreteria - Clavo",
    ]
    # Tras importar, el formulario queda listo para otra lista.
    assert vista._preview == []
    assert not vista._boton_importar.isEnabled()


def test_importar_sin_archivo_avisa(app, servicios, monkeypatch):
    avisos = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: avisos.append(a))
    vista = PantallaCargarLista(servicios)
    vista._proveedor.setCurrentText("Proveedor X")

    vista._importar()

    assert avisos
    assert servicios["list_service"].importados == []


def test_muestra_listas_cargadas_con_fecha_y_rojo_si_son_viejas(app, servicios):
    from datetime import timedelta

    from src.presentation.qt_table_helpers import _tema_oscuro, color_alerta_lista

    hoy = date.today()
    servicios["list_service"].listas = [
        UploadedList(
            filename="junio.xls",
            supplier="FGP",
            list_date=hoy - timedelta(days=90),
            id=1,
        ),
        UploadedList(
            filename="diciembre.xlsx",
            supplier="GMG",
            list_date=hoy - timedelta(days=5),
            id=2,
        ),
    ]

    vista = PantallaCargarLista(servicios)
    modelo = vista._tabla_listas.model()

    # Mas reciente primero, con la fecha de la lista (no la de carga).
    assert modelo.rowCount() == 2
    assert modelo.item(0, 0).text() == "GMG"
    assert modelo.item(0, 1).text() == (hoy - timedelta(days=5)).isoformat()
    assert modelo.item(0, 2).text() == "diciembre.xlsx"
    assert modelo.item(1, 0).text() == "FGP"
    # La lista de mas de 61 dias va en rojo.
    alerta = color_alerta_lista(_tema_oscuro())
    assert modelo.item(1, 0).foreground().color() == alerta
    assert modelo.item(1, 2).foreground().color() == alerta
    assert modelo.item(0, 0).foreground().color() != alerta


def test_eliminar_lista_seleccionada(app, servicios, monkeypatch):
    hoy = date.today()
    servicio = servicios["list_service"]
    servicio.listas = [
        UploadedList(filename="a.xlsx", supplier="FGP", list_date=hoy, id=5)
    ]
    monkeypatch.setattr(
        QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes
    )
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)

    vista = PantallaCargarLista(servicios)
    assert not vista._boton_eliminar_lista.isEnabled()

    vista._tabla_listas.selectRow(0)
    assert vista._boton_eliminar_lista.isEnabled()

    vista._boton_eliminar_lista.click()

    assert servicio.eliminadas == [5]
    assert vista._tabla_listas.model().rowCount() == 0
    assert not vista._boton_eliminar_lista.isEnabled()


def test_eliminar_lista_cancelado_no_borra(app, servicios, monkeypatch):
    hoy = date.today()
    servicio = servicios["list_service"]
    servicio.listas = [
        UploadedList(filename="a.xlsx", supplier="FGP", list_date=hoy, id=5)
    ]
    monkeypatch.setattr(
        QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.No
    )

    vista = PantallaCargarLista(servicios)
    vista._tabla_listas.selectRow(0)
    vista._boton_eliminar_lista.click()

    assert servicio.eliminadas == []
    assert vista._tabla_listas.model().rowCount() == 1


def test_ventana_principal_crea_pantalla_cargar_real(app, servicios):
    from src.presentation.qt_main_window import VentanaPrincipal

    ventana = VentanaPrincipal(servicios)
    ventana.show()
    ventana.ir_a("cargar")
    QTest.qWait(100)

    assert isinstance(ventana._creadas["cargar"], PantallaCargarLista)
    ventana.close()


def test_importar_modulo_no_carga_openpyxl_ni_xlrd():
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    code = (
        "import sys; sys.path.insert(0, '.'); "
        "import src.presentation.qt_load_list_view; "
        "sys.exit(0 if ('openpyxl' not in sys.modules and 'xlrd' not in sys.modules) else 1)"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=repo_root,
        capture_output=True,
    )
    assert result.returncode == 0, result.stderr.decode(errors="replace")
