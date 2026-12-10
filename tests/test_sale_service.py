import pytest
from datetime import date, datetime
from decimal import Decimal
from unittest.mock import create_autospec

from src.domain.entities import Product, Sale, SaleItem
from src.domain.interfaces import ISaleRepository, IProductRepository
from src.application.sale_service import SaleService


def make_product(**kw):
    defaults = dict(
        name="Martillo",
        category="Herramientas",
        supplier="Prov",
        list_date=date(2026, 7, 1),
        supplier_price=Decimal("100"),
        selling_price=Decimal("160"),
        unit_quantity=1,
        unit_price=Decimal("160"),
        price_usd=Decimal("100"),
        selling_price_usd=Decimal("160"),
    )
    defaults.update(kw)
    return Product(id=1, **defaults)


@pytest.fixture
def product_repo():
    return create_autospec(IProductRepository)


@pytest.fixture
def sale_repo():
    return create_autospec(ISaleRepository)


@pytest.fixture
def sale_service(sale_repo, product_repo):
    return SaleService(sale_repo, product_repo)


class TestRecordSale:
    def test_single_product(self, sale_service, sale_repo, product_repo):
        product_repo.get_by_id.return_value = make_product()
        sale_repo.add.side_effect = lambda s: Sale(
            id=1, items=s.items, created_at=s.created_at
        )

        result = sale_service.record_sale([(1, Decimal("2"))])

        assert len(result.items) == 1
        assert result.items[0].quantity == Decimal("2")
        assert result.items[0].unit_price == Decimal("160")
        assert result.total_amount == Decimal("320")

    def test_multiple_products(self, sale_service, sale_repo, product_repo):
        products = {
            1: make_product(
                name="M", selling_price=Decimal("200"), unit_price=Decimal("200")
            ),
            2: make_product(
                name="C", selling_price=Decimal("80"), unit_price=Decimal("80")
            ),
        }
        product_repo.get_by_id.side_effect = lambda pid: products.get(pid)
        sale_repo.add.side_effect = lambda s: Sale(
            id=1, items=s.items, created_at=s.created_at
        )

        result = sale_service.record_sale([(1, Decimal("2")), (2, Decimal("4"))])

        assert len(result.items) == 2
        assert result.total_amount == Decimal("720")

    def test_bulk_product_uses_unit_price(self, sale_service, sale_repo, product_repo):
        p = make_product(
            selling_price=Decimal("8000"),
            unit_quantity=100,
            unit_price=Decimal("80"),
        )
        product_repo.get_by_id.return_value = p
        sale_repo.add.side_effect = lambda s: Sale(
            id=1, items=s.items, created_at=s.created_at
        )

        result = sale_service.record_sale([(1, Decimal("5"))])

        assert result.items[0].unit_price == Decimal("80")
        assert result.total_amount == Decimal("400")

    def test_empty_items_raises_error(self, sale_service, sale_repo, product_repo):
        with pytest.raises(ValueError, match="al menos un producto"):
            sale_service.record_sale([])


class TestCalculateTotal:
    def test_calculate_total(self, sale_service, product_repo):
        products = {
            1: make_product(unit_price=Decimal("160")),
            2: make_product(name="C", unit_price=Decimal("80")),
        }
        product_repo.get_by_id.side_effect = lambda pid: products.get(pid)

        total = sale_service.calculate_total([(1, Decimal("2")), (2, Decimal("4"))])

        assert total == Decimal("640")


class TestSearchSales:
    def test_search_sales_delegates_to_repo(self, sale_service, sale_repo):
        sale_repo.search.return_value = []

        result = sale_service.search_sales("martillo", limit=10)

        sale_repo.search.assert_called_once_with("martillo", 10)
        assert result == []


class TestWeeklySummary:
    def test_agrupa_por_dia_calcula_ganancia_y_rango(self, sale_service, sale_repo):
        lunes = date(2026, 12, 7)
        ventas = [
            Sale(
                id=1,
                created_at=datetime(2026, 12, 7, 9, 0),
                items=[SaleItem(make_product(), Decimal("2"), Decimal("100"), Decimal("60"))],
            ),
            Sale(
                id=2,
                created_at=datetime(2026, 12, 7, 18, 0),
                items=[SaleItem(make_product(), Decimal("1"), Decimal("50"), Decimal("20"))],
            ),
            Sale(
                id=3,
                created_at=datetime(2026, 12, 13, 12, 0),  # domingo
                items=[SaleItem(make_product(), Decimal("1"), Decimal("80"), Decimal("30"))],
            ),
        ]
        sale_repo.get_by_date_range.return_value = ventas

        resumen = sale_service.weekly_summary(lunes)

        assert len(resumen) == 7
        assert resumen[0].day == lunes
        assert resumen[0].gross == Decimal("250")
        assert resumen[0].cost == Decimal("140")
        assert resumen[0].profit == Decimal("110")
        # Día sin ventas queda en cero.
        assert resumen[1].gross == Decimal("0")
        assert resumen[1].profit == Decimal("0")
        # Domingo (último) suma su venta.
        assert resumen[6].day == date(2026, 12, 13)
        assert resumen[6].gross == Decimal("80")
        assert resumen[6].profit == Decimal("50")
        # Se pidió el rango lunes -> lunes siguiente.
        sale_repo.get_by_date_range.assert_called_once_with(
            datetime(2026, 12, 7), datetime(2026, 12, 14)
        )

    def test_semana_sin_ventas_devuelve_siete_ceros(self, sale_service, sale_repo):
        sale_repo.get_by_date_range.return_value = []

        resumen = sale_service.weekly_summary(date(2026, 12, 7))

        assert len(resumen) == 7
        assert all(d.gross == Decimal("0") for d in resumen)
        assert all(d.profit == Decimal("0") for d in resumen)
