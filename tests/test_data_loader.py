
import pytest

from src.backend.data_loader import DataLoader


@pytest.fixture
def loader():
    return DataLoader()


def test_sample_data_loads_successfully(loader):
    """Verify that all essential datasets load successfully."""

    assert not loader.warehouses_df.empty
    assert not loader.products_df.empty
    assert not loader.sales_df.empty
    assert not loader.suppliers_df.empty
    assert not loader.transport_df.empty


def test_data_validation_passes(loader):
    """Verify that valid sample data passes all validation."""

    assert loader.validate_data() is True


def test_business_rules_reject_negative_warehouse_capacity(loader):
    """Verify that negative warehouse capacity is rejected."""

    loader.warehouses_df.loc[
        loader.warehouses_df.index[0], "capacity"
    ] = -100

    assert loader.validate_business_rules() is False


def test_business_rules_reject_invalid_supplier_reliability(loader):
    """Verify that supplier reliability outside 0-100 is rejected."""

    loader.suppliers_df.loc[
        loader.suppliers_df.index[0], "reliability_score"
    ] = 150

    assert loader.validate_business_rules() is False


def test_sku_validation_rejects_negative_stock(loader):
    """Verify that negative SKU inventory is rejected."""

    loader.warehouse_product_inventory_df.loc[
        loader.warehouse_product_inventory_df.index[0],
        "stock_quantity"
    ] = -10

    assert loader.validate_sku_inventory() is False
