"""Prueba el dialogo de Configuracion de la interfaz PySide6."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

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

    assert dialogo._carpeta.text() == "backups"
    assert dialogo._conservar.text() == "10"
    # USD/margen ya no se configuran en la UI
    assert not hasattr(dialogo, "_usd")
    assert not hasattr(dialogo, "_margen")


def test_guardar_actualiza_configuracion(app, settings, monkeypatch):
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    dialogo = DialogoConfiguracion(settings, ProductServiceFalso([]))

    dialogo._carpeta.setText("respaldos")
    dialogo._conservar.setText("5")
    dialogo._guardar()

    assert settings.get_backup_dir() == "respaldos"
    assert settings.get_backup_keep() == 5


def test_valor_invalido_no_guarda(app, settings, monkeypatch):
    avisos = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: avisos.append(a))
    dialogo = DialogoConfiguracion(settings, ProductServiceFalso([]))

    dialogo._conservar.setText("no-numero")
    dialogo._guardar()

    assert avisos
    assert settings.get_backup_keep() == 10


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
