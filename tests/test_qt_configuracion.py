"""Prueba el dialogo de Configuracion de la interfaz PySide6."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication, QMessageBox

from src.application.settings_service import SettingsService
from src.presentation.qt_main_window import VentanaPrincipal
from src.presentation.qt_settings_dialog import DialogoConfiguracion


class RepoSettingsFalso:
    def __init__(self):
        self.datos = {}

    def get(self, clave, default=None):
        return self.datos.get(clave, default)

    def set(self, clave, valor):
        self.datos[clave] = valor


class ProductServiceFalso:
    def __init__(self, productos):
        self.productos = productos
        self.recalculados = []

    def get_all_products(self):
        return list(self.productos)

    def recalculate_from_supplier_price(self, producto):
        self.recalculados.append(producto)


@pytest.fixture(scope="module")
def app():
    aplicacion = QApplication.instance() or QApplication([])
    yield aplicacion


@pytest.fixture
def settings():
    return SettingsService(RepoSettingsFalso())


def test_carga_valores_actuales(app, settings):
    dialogo = DialogoConfiguracion(settings, ProductServiceFalso([]))

    assert dialogo._usd.text() == "1500"
    assert dialogo._margen.text() == "160"
    assert dialogo._carpeta.text() == "backups"
    assert dialogo._conservar.text() == "10"


def test_guardar_actualiza_configuracion(app, settings, monkeypatch):
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    dialogo = DialogoConfiguracion(settings, ProductServiceFalso([]))

    dialogo._carpeta.setText("respaldos")
    dialogo._conservar.setText("5")
    dialogo._guardar()

    assert settings.get_backup_dir() == "respaldos"
    assert settings.get_backup_keep() == 5
    assert settings.get_usd_rate() == Decimal("1500")


def test_valor_invalido_no_guarda(app, settings, monkeypatch):
    avisos = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: avisos.append(a))
    dialogo = DialogoConfiguracion(settings, ProductServiceFalso([]))

    dialogo._usd.setText("no-numero")
    dialogo._guardar()

    assert avisos
    assert settings.get_usd_rate() == Decimal("1500")


def test_cambio_de_tipo_de_cambio_recalcula(app, settings, monkeypatch):
    productos = [object(), object(), object()]
    producto_service = ProductServiceFalso(productos)
    monkeypatch.setattr(
        QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes
    )
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)

    dialogo = DialogoConfiguracion(settings, producto_service)
    dialogo._usd.setText("2000")
    dialogo._guardar()

    assert settings.get_usd_rate() == Decimal("2000")
    assert producto_service.recalculados == productos


def test_ventana_abre_dialogo_de_configuracion(app, monkeypatch):
    import src.presentation.qt_settings_dialog as modulo

    creados = []

    class DialogoFalso:
        def __init__(self, settings_service, product_service, parent=None):
            creados.append((settings_service, product_service))

        def exec(self):
            return 0

    monkeypatch.setattr(modulo, "DialogoConfiguracion", DialogoFalso)

    settings_service = object()
    product_service = object()
    ventana = VentanaPrincipal(
        {"settings_service": settings_service, "product_service": product_service}
    )
    ventana.abrir_configuracion()

    assert creados == [(settings_service, product_service)]
    ventana.close()
