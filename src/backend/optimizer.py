import logging
import time
from math import radians, sin, cos, sqrt, atan2
from datetime import datetime
from getpass import getuser
from typing import Dict, Any

import pandas as pd
import numpy as np


class InventoryOptimizer:
    """Greedy order allocation using warehouse-level product SKU inventory."""

    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.solver_time = 20  # Reserved for a future solver implementation
        self.current_datetime = datetime.now().isoformat(timespec="seconds")
        self.current_user = getuser()

    def calculate_distance(
        self,
        warehouse_row: pd.Series,
        order_row: pd.Series
    ) -> float:
        """Calculate warehouse-to-delivery distance using Haversine formula."""
        try:
            lat1 = float(warehouse_row["latitude"])
            lon1 = float(warehouse_row["longitude"])
            lat2 = float(order_row["delivery_latitude"])
            lon2 = float(order_row["delivery_longitude"])

            coordinates = [lat1, lon1, lat2, lon2]
            if not all(np.isfinite(value) for value in coordinates):
                return float("inf")

            if not (
                -90 <= lat1 <= 90
                and -90 <= lat2 <= 90
                and -180 <= lon1 <= 180
                and -180 <= lon2 <= 180
            ):
                return float("inf")

            lat1, lon1, lat2, lon2 = map(
                radians, [lat1, lon1, lat2, lon2]
            )

            dlat = lat2 - lat1
            dlon = lon2 - lon1
            a = (
                sin(dlat / 2) ** 2
                + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
            )
            a = min(1.0, max(0.0, a))
            c = 2 * atan2(sqrt(a), sqrt(1 - a))
            return 6371 * c

        except (KeyError, TypeError, ValueError, OverflowError) as e:
            self.logger.warning("Distance calculation failed: %s", e)
            return float("inf")

    def optimize(
        self,
        warehouses: pd.DataFrame,
        orders: pd.DataFrame,
        warehouse_product_inventory: pd.DataFrame = None,
    ) -> Dict[str, Any]:
        """
        Allocate orders with product-specific stock.

        warehouse_product_inventory must contain warehouse_id, product_id,
        and stock_quantity. If omitted, the legacy aggregate-stock allocation
        is deliberately rejected to prevent allocating the wrong SKU.
        """
        optimization_start_time = time.time()

        required_warehouse_columns = {
            "warehouse_id", "name", "capacity", "current_stock",
            "storage_cost", "latitude", "longitude",
        }
        required_order_columns = {
            "order_id", "product_id", "quantity",
            "delivery_latitude", "delivery_longitude",
        }
        required_inventory_columns = {
            "warehouse_id", "product_id", "stock_quantity",
        }

        try:
            if not isinstance(warehouses, pd.DataFrame):
                raise TypeError("Warehouses must be a pandas DataFrame.")
            if not isinstance(orders, pd.DataFrame):
                raise TypeError("Orders must be a pandas DataFrame.")
            if not isinstance(warehouse_product_inventory, pd.DataFrame):
                raise TypeError(
                    "SKU inventory must be provided as a pandas DataFrame."
                )

            missing_warehouse_columns = (
                required_warehouse_columns - set(warehouses.columns)
            )
            missing_order_columns = required_order_columns - set(orders.columns)
            missing_inventory_columns = (
                required_inventory_columns
                - set(warehouse_product_inventory.columns)
            )

            if missing_warehouse_columns:
                raise ValueError(
                    f"Missing warehouse columns: {missing_warehouse_columns}"
                )
            if missing_order_columns:
                raise ValueError(
                    f"Missing order columns: {missing_order_columns}"
                )
            if missing_inventory_columns:
                raise ValueError(
                    f"Missing SKU inventory columns: {missing_inventory_columns}"
                )

            warehouse_data = warehouses.copy()
            order_data = orders.copy()
            sku_inventory = warehouse_product_inventory.copy()

            if warehouse_data["warehouse_id"].isna().any():
                raise ValueError("Warehouse IDs cannot be missing.")
            if warehouse_data["warehouse_id"].duplicated().any():
                raise ValueError("Warehouse IDs must be unique.")
            if order_data["order_id"].isna().any():
                raise ValueError("Order IDs cannot be missing.")
            if order_data["order_id"].duplicated().any():
                raise ValueError("Order IDs must be unique.")
            if order_data["product_id"].isna().any():
                raise ValueError("Order product IDs cannot be missing.")
            if sku_inventory[
                ["warehouse_id", "product_id", "stock_quantity"]
            ].isnull().any().any():
                raise ValueError("SKU inventory cannot contain null values.")
            if sku_inventory.duplicated(
                subset=["warehouse_id", "product_id"]
            ).any():
                raise ValueError("Duplicate warehouse-product inventory rows.")

            for column in ["capacity", "current_stock", "storage_cost"]:
                warehouse_data[column] = pd.to_numeric(
                    warehouse_data[column], errors="raise"
                )
            order_data["quantity"] = pd.to_numeric(
                order_data["quantity"], errors="raise"
            )
            sku_inventory["stock_quantity"] = pd.to_numeric(
                sku_inventory["stock_quantity"], errors="raise"
            )

            numeric_warehouse_values = warehouse_data[
                ["capacity", "current_stock", "storage_cost"]
            ].to_numpy(dtype=float)
            numeric_order_values = order_data["quantity"].to_numpy(dtype=float)
            numeric_sku_values = sku_inventory[
                "stock_quantity"
            ].to_numpy(dtype=float)

            if not np.isfinite(numeric_warehouse_values).all():
                raise ValueError("Warehouse values must be finite.")
            if not np.isfinite(numeric_order_values).all():
                raise ValueError("Order quantities must be finite.")
            if not np.isfinite(numeric_sku_values).all():
                raise ValueError("SKU stock quantities must be finite.")
            if (warehouse_data["capacity"] <= 0).any():
                raise ValueError("Warehouse capacity must be positive.")
            if (warehouse_data["current_stock"] < 0).any():
                raise ValueError("Aggregate warehouse stock cannot be negative.")
            if (
                warehouse_data["current_stock"]
                > warehouse_data["capacity"]
            ).any():
                raise ValueError("Warehouse stock cannot exceed capacity.")
            if (warehouse_data["storage_cost"] < 0).any():
                raise ValueError("Storage cost cannot be negative.")
            if (order_data["quantity"] <= 0).any():
                raise ValueError("Order quantities must be positive.")
            if (sku_inventory["stock_quantity"] < 0).any():
                raise ValueError("SKU stock quantities cannot be negative.")
            if (sku_inventory["stock_quantity"] % 1 != 0).any():
                raise ValueError("SKU stock quantities must be whole numbers.")

            warehouse_ids = set(warehouse_data["warehouse_id"])
            if not set(sku_inventory["warehouse_id"]).issubset(warehouse_ids):
                raise ValueError("SKU inventory contains unknown warehouse IDs.")

            for column in ["latitude", "longitude"]:
                warehouse_data[column] = pd.to_numeric(
                    warehouse_data[column], errors="raise"
                )
            for column in ["delivery_latitude", "delivery_longitude"]:
                order_data[column] = pd.to_numeric(
                    order_data[column], errors="raise"
                )

            # Validate warehouse aggregate stock against the sum of SKU stocks.
            sku_totals = sku_inventory.groupby("warehouse_id")[
                "stock_quantity"
            ].sum()
            aggregate_totals = warehouse_data.set_index(
                "warehouse_id"
            )["current_stock"]

            if set(sku_totals.index) != set(aggregate_totals.index):
                raise ValueError(
                    "SKU inventory must contain records for every warehouse."
                )
            if not sku_totals.sort_index().equals(
                aggregate_totals.sort_index()
            ):
                raise ValueError(
                    "SKU stock totals do not reconcile with warehouse current_stock."
                )

            # Mutable stock balance, keyed by (warehouse_id, product_id).
            stock_balance = {
                (row["warehouse_id"], row["product_id"]):
                    float(row["stock_quantity"])
                for _, row in sku_inventory.iterrows()
            }

            results = {
                "allocation_plan": {},
                "warehouse_utilization": {},
                "unfulfilled_orders": [],
                "total_cost": 0.0,
                "solving_time": 0.0,
                "status": "In Progress",
                "optimization_timestamp": self.current_datetime,
                "optimization_user": self.current_user,
            }

            # Greedy heuristic: process larger orders first, preserving stable
            # input order when order quantities are equal.
            order_data = order_data.sort_values(
                by="quantity", ascending=False, kind="stable"
            )

            allocated_by_warehouse = {
                warehouse_id: 0.0
                for warehouse_id in warehouse_data["warehouse_id"]
            }

            for _, order in order_data.iterrows():
                product_id = order["product_id"]
                quantity = float(order["quantity"])
                best_allocation = None

                for _, warehouse in warehouse_data.iterrows():
                    warehouse_id = warehouse["warehouse_id"]
                    available_stock = stock_balance.get(
                        (warehouse_id, product_id), 0.0
                    )

                    # Crucial SKU constraint: only the ordered product's stock
                    # can fulfill this order.
                    if available_stock < quantity:
                        continue

                    distance = self.calculate_distance(warehouse, order)
                    if not np.isfinite(distance):
                        continue

                    transportation_cost = distance * 10
                    storage_cost = (
                        float(warehouse["storage_cost"])
                        * quantity
                        * 0.01
                    )
                    estimated_cost = transportation_cost + storage_cost

                    if (
                        best_allocation is None
                        or estimated_cost < best_allocation["cost"]
                    ):
                        best_allocation = {
                            "warehouse_id": warehouse_id,
                            "product_id": product_id,
                            "cost": estimated_cost,
                            "distance": distance,
                            "available_stock": available_stock,
                        }

                if best_allocation is None:
                    product_stock_total = sum(
                        stock
                        for (wh_id, sku_id), stock in stock_balance.items()
                        if sku_id == product_id
                    )
                    results["unfulfilled_orders"].append({
                        "order_id": order["order_id"],
                        "product_id": product_id,
                        "quantity": quantity,
                        "product_stock_total": product_stock_total,
                        "reason": (
                            "Insufficient stock of this SKU in any single "
                            "warehouse or no valid warehouse route"
                        ),
                    })
                    continue

                warehouse_id = best_allocation["warehouse_id"]
                allocation_record = {
                    "order_id": order["order_id"],
                    "product_id": product_id,
                    "quantity": quantity,
                    "cost": best_allocation["cost"],
                    "distance": best_allocation["distance"],
                }

                if warehouse_id not in results["allocation_plan"]:
                    results["allocation_plan"][warehouse_id] = []
                results["allocation_plan"][warehouse_id].append(
                    allocation_record
                )

                stock_balance[(warehouse_id, product_id)] -= quantity
                allocated_by_warehouse[warehouse_id] += quantity
                results["total_cost"] += best_allocation["cost"]

            # Build warehouse statistics, keeping existing output structure.
            for _, warehouse in warehouse_data.iterrows():
                warehouse_id = warehouse["warehouse_id"]
                initial_stock = float(warehouse["current_stock"])

                remaining_stock = sum(
                    stock
                    for (wh_id, _sku_id), stock in stock_balance.items()
                    if wh_id == warehouse_id
                )

                results["warehouse_utilization"][warehouse_id] = {
                    "warehouse_name": warehouse["name"],
                    "initial_stock": initial_stock,
                    "used_capacity": allocated_by_warehouse[warehouse_id],
                    "remaining_stock": remaining_stock,
                    "total_capacity": float(warehouse["capacity"]),
                    "utilization_percentage": (
                        remaining_stock / float(warehouse["capacity"]) * 100
                    ),
                }

            total_orders = len(order_data)
            fulfilled_orders = (
                total_orders - len(results["unfulfilled_orders"])
            )
            fulfillment_rate = (
                fulfilled_orders / total_orders * 100
                if total_orders > 0
                else 0.0
            )

            results["performance_metrics"] = {
                "total_orders": total_orders,
                "fulfilled_orders": fulfilled_orders,
                "fulfillment_rate": fulfillment_rate,
                "average_cost_per_order": (
                    results["total_cost"] / fulfilled_orders
                    if fulfilled_orders > 0
                    else 0.0
                ),
            }

            results["solving_time"] = time.time() - optimization_start_time
            results["status"] = "Completed"

            self.logger.info(
                "SKU-aware optimization completed: %s/%s orders fulfilled",
                fulfilled_orders,
                total_orders,
            )
            return results

        except Exception as e:
            self.logger.error("Optimization error: %s", e)
            raise ValueError(f"Optimization error: {e}") from e

    def get_optimization_summary(
        self,
        results: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Generate a concise summary of optimization results."""
        try:
            metrics = results["performance_metrics"]
            return {
                "total_cost": round(results["total_cost"], 2),
                "total_orders": metrics["total_orders"],
                "fulfilled_orders": metrics["fulfilled_orders"],
                "fulfillment_rate": round(
                    metrics["fulfillment_rate"], 1
                ),
                "average_cost_per_order": round(
                    metrics["average_cost_per_order"], 2
                ),
                "solving_time": round(results["solving_time"], 2),
                "status": results["status"],
                "timestamp": results["optimization_timestamp"],
            }
        except (KeyError, TypeError, ValueError) as e:
            self.logger.error("Summary generation failed: %s", e)
            return {}