
import logging
import time
from math import radians, sin, cos, sqrt, atan2
from datetime import datetime
from getpass import getuser
from typing import Dict, Any

import pandas as pd
import numpy as np


class InventoryOptimizer:
    """Greedy inventory allocation optimizer."""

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
        """Calculate warehouse-to-delivery distance using the Haversine formula."""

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

            # Prevent floating-point rounding from invalidating sqrt().
            a = min(1.0, max(0.0, a))

            c = 2 * atan2(sqrt(a), sqrt(1 - a))

            return 6371 * c  # Earth radius in kilometers

        except (KeyError, TypeError, ValueError, OverflowError) as e:
            self.logger.warning("Distance calculation failed: %s", e)
            return float("inf")

    def optimize(
        self,
        warehouses: pd.DataFrame,
        orders: pd.DataFrame
    ) -> Dict[str, Any]:
        """Allocate orders using a greedy warehouse-selection heuristic."""

        optimization_start_time = time.time()

        required_warehouse_columns = {
            "warehouse_id",
            "name",
            "capacity",
            "current_stock",
            "storage_cost",
            "latitude",
            "longitude",
        }

        required_order_columns = {
            "order_id",
            "quantity",
            "delivery_latitude",
            "delivery_longitude",
        }

        try:
            if not isinstance(warehouses, pd.DataFrame):
                raise TypeError("Warehouses must be a pandas DataFrame.")

            if not isinstance(orders, pd.DataFrame):
                raise TypeError("Orders must be a pandas DataFrame.")

            missing_warehouse_columns = (
                required_warehouse_columns - set(warehouses.columns)
            )

            missing_order_columns = (
                required_order_columns - set(orders.columns)
            )

            if missing_warehouse_columns:
                raise ValueError(
                    f"Missing warehouse columns: {missing_warehouse_columns}"
                )

            if missing_order_columns:
                raise ValueError(
                    f"Missing order columns: {missing_order_columns}"
                )

            if warehouses["warehouse_id"].isna().any():
                raise ValueError("Warehouse IDs cannot be missing.")

            if warehouses["warehouse_id"].duplicated().any():
                raise ValueError("Warehouse IDs must be unique.")

            warehouse_inventory = warehouses.copy()
            orders = orders.copy()

            # Validate numeric inputs.
            for column in ["capacity", "current_stock", "storage_cost"]:
                warehouse_inventory[column] = pd.to_numeric(
                    warehouse_inventory[column], errors="raise"
                )

            orders["quantity"] = pd.to_numeric(
                orders["quantity"], errors="raise"
            )

            warehouse_values = warehouse_inventory[
                ["capacity", "current_stock", "storage_cost"]
            ].to_numpy(dtype=float)

            order_quantities = orders["quantity"].to_numpy(dtype=float)

            if not np.isfinite(warehouse_values).all():
                raise ValueError("Warehouse values must be finite.")

            if not np.isfinite(order_quantities).all():
                raise ValueError("Order quantities must be finite.")

            if (warehouse_inventory["capacity"] <= 0).any():
                raise ValueError("Warehouse capacity must be positive.")

            if (warehouse_inventory["current_stock"] < 0).any():
                raise ValueError("Warehouse stock cannot be negative.")

            if (
                warehouse_inventory["current_stock"]
                > warehouse_inventory["capacity"]
            ).any():
                raise ValueError("Warehouse stock cannot exceed capacity.")

            if (warehouse_inventory["storage_cost"] < 0).any():
                raise ValueError("Storage cost cannot be negative.")

            if (orders["quantity"] <= 0).any():
                raise ValueError("Order quantities must be positive.")

            if orders["order_id"].isna().any():
                raise ValueError("Order IDs cannot be missing.")

            if orders["order_id"].duplicated().any():
                raise ValueError("Order IDs must be unique.")

            # Validate coordinates before allocation.
            for column in ["latitude", "longitude"]:
                warehouse_inventory[column] = pd.to_numeric(
                    warehouse_inventory[column], errors="raise"
                )

            for column in [
                "delivery_latitude",
                "delivery_longitude",
            ]:
                orders[column] = pd.to_numeric(
                    orders[column], errors="raise"
                )

            # Keep the existing result interface for app compatibility.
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

            # Stable order: larger orders first.
            # This is a heuristic and not guaranteed to maximize fulfillment.
            orders = orders.sort_values(
                by="quantity",
                ascending=False,
                kind="stable",
            )

            # Track cumulative allocation per warehouse.
            allocated_quantities = {
                warehouse_id: 0.0
                for warehouse_id in warehouse_inventory["warehouse_id"]
            }

            # Greedy allocation.
            for _, order in orders.iterrows():
                quantity = float(order["quantity"])
                best_allocation = None

                for _, warehouse in warehouse_inventory.iterrows():
                    if warehouse["current_stock"] < quantity:
                        continue

                    distance = self.calculate_distance(warehouse, order)

                    if not np.isfinite(distance):
                        continue

                    # Existing project's estimated cost formula.
                    transportation_cost = distance * 10

                    storage_cost = (
                        float(warehouse["storage_cost"])
                        * quantity
                        * 0.01
                    )

                    estimated_cost = (
                        transportation_cost + storage_cost
                    )

                    if (
                        best_allocation is None
                        or estimated_cost < best_allocation["cost"]
                    ):
                        best_allocation = {
                            "warehouse_id": warehouse["warehouse_id"],
                            "cost": estimated_cost,
                            "distance": distance,
                        }

                if best_allocation is None:
                    results["unfulfilled_orders"].append({
                        "order_id": order["order_id"],
                        "quantity": quantity,
                        "reason": (
                            "Insufficient stock or no valid warehouse route"
                        ),
                    })
                    continue

                warehouse_id = best_allocation["warehouse_id"]

                if warehouse_id not in results["allocation_plan"]:
                    results["allocation_plan"][warehouse_id] = []

                results["allocation_plan"][warehouse_id].append({
                    "order_id": order["order_id"],
                    "quantity": quantity,
                    "cost": best_allocation["cost"],
                    "distance": best_allocation["distance"],
                })

                mask = (
                    warehouse_inventory["warehouse_id"] == warehouse_id
                )

                warehouse_inventory.loc[mask, "current_stock"] -= quantity

                allocated_quantities[warehouse_id] += quantity

                results["total_cost"] += best_allocation["cost"]

            # Build cumulative warehouse statistics.
            for _, warehouse in warehouses.iterrows():
                warehouse_id = warehouse["warehouse_id"]

                initial_stock = float(warehouse["current_stock"])
                remaining_stock = float(
                    warehouse_inventory.loc[
                        warehouse_inventory["warehouse_id"] == warehouse_id,
                        "current_stock",
                    ].iloc[0]
                )

                allocated_quantity = allocated_quantities[warehouse_id]

                results["warehouse_utilization"][warehouse_id] = {
                    "warehouse_name": warehouse["name"],
                    "initial_stock": initial_stock,
                    "used_capacity": allocated_quantity,
                    "remaining_stock": remaining_stock,
                    "total_capacity": float(warehouse["capacity"]),
                    "utilization_percentage": (
                        remaining_stock / float(warehouse["capacity"]) * 100
                    ),
                }

            # Performance metrics.
            total_orders = len(orders)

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

            results["solving_time"] = (
                time.time() - optimization_start_time
            )

            results["status"] = "Completed"

            self.logger.info(
                "Optimization completed: %s/%s orders fulfilled",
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
