"""
PUNTO DE ENTRADA DE LA APLICACION.

Ensambla el grafo de dependencias siguiendo el patron de
Inyeccion de Dependencias (Dependency Injection).

Flujo de ensamblado:
1. Inicializar base de datos SQLite (crear tablas si no existen)
2. Crear repositorios (Infrastructure Layer)
3. Crear servicios inyectando los repositorios (Application Layer)
4. Crear la ventana principal PySide6 inyectando los servicios
5. Iniciar el bucle de eventos de la GUI

Este es el UNICO lugar donde se ensamblan las dependencias
(Composition Root). Ninguna otra parte del codigo crea instancias
de repositorios o servicios directamente.
"""

import sys
import os

# Asegurar que el directorio raiz esta en sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.infrastructure.database import init_db, DB_PATH
from src.infrastructure.backup import create_backup
from src.infrastructure.product_repository import SQLiteProductRepository
from src.infrastructure.sale_repository import SQLiteSaleRepository
from src.infrastructure.expense_repository import SQLiteExpenseRepository
from src.infrastructure.settings_repository import SQLiteSettingsRepository
from src.infrastructure.missing_item_repository import SQLiteMissingItemRepository
from src.infrastructure.uploaded_list_repository import SQLiteUploadedListRepository
from src.application.product_service import ProductService
from src.application.sale_service import SaleService
from src.application.expense_service import ExpenseService
from src.application.report_service import ReportService
from src.application.list_service import ListService
from src.application.settings_service import SettingsService
from src.application.missing_item_service import MissingItemService


def _crear_servicios():
    """
    Crea repositorios y servicios de aplicacion (Composition Root).

    Lo usan la app PySide6 y el script de medicion de rendimiento.
    """
    # 1. Asegurar que la base de datos y tablas existen
    init_db()

    # 2. Crear repositorios (implementaciones concretas de las interfaces)
    product_repo = SQLiteProductRepository()
    sale_repo = SQLiteSaleRepository(product_repo)  # SaleRepo necesita ProductRepo
    expense_repo = SQLiteExpenseRepository()
    settings_repo = SQLiteSettingsRepository()
    missing_repo = SQLiteMissingItemRepository()

    # 3. Crear servicios de aplicacion (inyectando repositorios)
    settings_service = SettingsService(settings_repo)
    product_service = ProductService(product_repo, settings_service)
    sale_service = SaleService(sale_repo, product_repo)
    expense_service = ExpenseService(expense_repo)
    report_service = ReportService(sale_repo, expense_repo)
    uploaded_list_repo = SQLiteUploadedListRepository()
    list_service = ListService(product_repo, uploaded_list_repo)
    missing_service = MissingItemService(missing_repo)

    return {
        "product_service": product_service,
        "sale_service": sale_service,
        "expense_service": expense_service,
        "report_service": report_service,
        "list_service": list_service,
        "settings_service": settings_service,
        "missing_service": missing_service,
    }


def _crear_backup_on_close(settings_service):
    """Devuelve el callback de backup automatico que se ejecuta al cerrar."""

    def _hacer_backup():
        create_backup(
            DB_PATH,
            settings_service.get_backup_dir(),
            settings_service.get_backup_keep(),
        )

    return _hacer_backup


def main():
    """Punto de entrada de la aplicacion PySide6."""
    from src.presentation.qt_app import ejecutar

    servicios = _crear_servicios()
    # En modo demo (FERRETERIA_DB) no se rota el backup real al cerrar.
    backup = None if os.environ.get("FERRETERIA_DB") else _crear_backup_on_close(servicios["settings_service"])
    sys.exit(ejecutar(servicios, backup_on_close=backup))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        import traceback

        traceback.print_exc()
        input("\nPresione Enter para salir...")
