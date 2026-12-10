"""Dialogo de Configuracion de la interfaz PySide6.

Permite modificar la carpeta de backups y cuantos backups se conservan.
La vista nunca ejecuta SQL.
"""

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
        self._carpeta.setText(self._settings.get_backup_dir())
        self._conservar.setText(str(self._settings.get_backup_keep()))

    def _guardar(self):
        if self._settings is None:
            self.accept()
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
            self._settings.set_backup_dir(self._carpeta.text().strip())
            self._settings.set_backup_keep(conservar)
        except ValueError as error:
            QMessageBox.critical(self, "Error", str(error))
            return

        QMessageBox.information(self, "Éxito", "Configuración guardada.")
        self.accept()
