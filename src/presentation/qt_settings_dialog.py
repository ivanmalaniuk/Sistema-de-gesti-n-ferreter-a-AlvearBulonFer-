"""Dialogo de Configuracion de la interfaz PySide6.

Permite modificar el tipo de cambio USD, el margen de ganancia, la carpeta de
backups y cuantos backups se conservan, usando SettingsService. Si el tipo de
cambio o el margen cambian, ofrece recalcular los precios de todos los
productos con ProductService. La vista nunca ejecuta SQL.
"""

from decimal import Decimal, InvalidOperation

from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)


class DialogoConfiguracion(QDialog):
    """Dialogo modal de configuracion global."""

    def __init__(self, settings_service, product_service=None, parent=None):
        super().__init__(parent)
        self._settings = settings_service
        self._product_service = product_service

        self.setWindowTitle("Configuración")
        self.setObjectName("fondo")
        self.setModal(True)
        self.setMinimumWidth(460)

        self._construir_ui()
        self._cargar_valores()

    def _construir_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)

        titulo = QLabel("Configuración General")
        titulo.setObjectName("tituloPantalla")
        layout.addWidget(titulo)

        formulario = QFormLayout()
        formulario.setSpacing(10)

        self._usd = QLineEdit()
        formulario.addRow("Tipo de cambio USD ($):", self._usd)

        self._margen = QLineEdit()
        formulario.addRow("Margen de ganancia (%):", self._margen)

        ayuda_margen = QLabel(
            "El margen se aplica automáticamente al cargar listas de precios."
        )
        ayuda_margen.setObjectName("subtitulo")
        ayuda_margen.setWordWrap(True)
        formulario.addRow("", ayuda_margen)

        self._carpeta = QLineEdit()
        formulario.addRow("Carpeta de backups:", self._carpeta)

        self._conservar = QLineEdit()
        formulario.addRow("Backups a conservar:", self._conservar)

        ayuda_backup = QLabel(
            "Al cerrar la app se guarda un backup y se eliminan los más viejos."
        )
        ayuda_backup.setObjectName("subtitulo")
        ayuda_backup.setWordWrap(True)
        formulario.addRow("", ayuda_backup)

        layout.addLayout(formulario)

        botones = QHBoxLayout()
        botones.addStretch(1)
        cancelar = QPushButton("Cancelar")
        cancelar.clicked.connect(self.reject)
        botones.addWidget(cancelar)
        guardar = QPushButton("Guardar")
        guardar.setProperty("primario", True)
        guardar.clicked.connect(self._guardar)
        botones.addWidget(guardar)
        layout.addLayout(botones)

    def _cargar_valores(self):
        if self._settings is None:
            return
        self._usd.setText(str(self._settings.get_usd_rate()))
        self._margen.setText(str(self._settings.get_profit_margin()))
        self._carpeta.setText(self._settings.get_backup_dir())
        self._conservar.setText(str(self._settings.get_backup_keep()))

    def _leer_decimal(self, texto):
        return Decimal(texto.replace(",", ".").strip())

    def _guardar(self):
        if self._settings is None:
            self.accept()
            return

        try:
            usd = self._leer_decimal(self._usd.text())
            margen = self._leer_decimal(self._margen.text())
        except (InvalidOperation, ValueError):
            QMessageBox.warning(
                self, "Error", "Ingrese valores numéricos válidos."
            )
            return

        try:
            conservar = int(self._conservar.text().strip())
        except ValueError:
            QMessageBox.warning(
                self, "Error", "Los backups a conservar deben ser un número entero."
            )
            return
        if conservar < 1:
            QMessageBox.warning(
                self, "Error", "Los backups a conservar deben ser al menos 1."
            )
            return

        try:
            tipo_viejo = self._settings.get_usd_rate()
            margen_viejo = self._settings.get_profit_margin()
            self._settings.set_usd_rate(usd)
            self._settings.set_profit_margin(margen)
            self._settings.set_backup_dir(self._carpeta.text().strip())
            self._settings.set_backup_keep(conservar)
        except ValueError as error:
            QMessageBox.critical(self, "Error", str(error))
            return

        if (usd != tipo_viejo or margen != margen_viejo) and self._product_service:
            respuesta = QMessageBox.question(
                self,
                "Recalcular",
                "¿Desea recalcular los precios de todos los productos\n"
                "con los nuevos valores?",
            )
            if respuesta == QMessageBox.StandardButton.Yes:
                recalculados = 0
                errores = 0
                for producto in self._product_service.get_all_products():
                    try:
                        self._product_service.recalculate_from_supplier_price(producto)
                        recalculados += 1
                    except Exception:  # noqa: BLE001 - se informa el conteo
                        errores += 1
                QMessageBox.information(
                    self,
                    "Recalculados",
                    f"Precios recalculados: {recalculados}\nErrores: {errores}",
                )

        QMessageBox.information(self, "Éxito", "Configuración guardada.")
        self.accept()
