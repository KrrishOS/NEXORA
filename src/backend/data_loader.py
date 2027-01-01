import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, Optional
import logging
import sqlite3


class DataLoader:
    def __init__(self, uploaded_files=None, db_config=None, sqlite_file=None):
        """Initialize the loader, load data, and validate it."""
        logging.basicConfig(level=logging.INFO)
        self.logger = logging.getLogger(__name__)

        # Existing audit metadata (can be made dynamic in a later improvement).
        self.current_user = "tanishpoddar"
        self.current_datetime = "2025-03-24 20:47:08"

        # Initialize all dataframes.
        self.warehouses_df = None
        self.sales_df = None
        self.products_df = None
        self.suppliers_df = None
        self.transport_df = None
        self.warehouse_product_inventory_df = None

        # Load data from the selected source.
        if uploaded_files:
            self.load_uploaded_files(uploaded_files)
        elif db_config:
            self.load_from_database(db_config)
        elif sqlite_file:
            self.load_from_sqlite(sqlite_file)
        else:
            self.load_sample_data()

        if not self.validate_data():
            raise ValueError("Data validation failed")

    def load_sample_data(self):
        """Load sample datasets from CSV files."""
        try:
            self.warehouses_df = pd.read_csv("data/sample_warehouses.csv")
            self.sales_df = pd.read_csv("data/sample_sales.csv")
            self.products_df = pd.read_csv("data/product_inventory.csv")
            self.suppliers_df = pd.read_csv("data/supplier_info.csv")
            self.transport_df = pd.read_csv("data/transportation_costs.csv")
            self.warehouse_product_inventory_df = pd.read_csv(
                "data/warehouse_product_inventory.csv"
            )

            self.process_data()
            self.logger.info("Sample data loaded successfully")
        except Exception as e:
            self.logger.error(f"Error loading sample data: {str(e)}")
            raise

    def process_data(self):
        """Apply common date and numeric conversions to loaded data."""
        try:
            date_columns = {
                "sales_df": ["date", "delivery_deadline"],
                "warehouses_df": ["last_updated"],
            }

            for df_name, columns in date_columns.items():
                df = getattr(self, df_name)
                if df is not None:
                    for col in columns:
                        if col in df.columns:
                            df[col] = pd.to_datetime(df[col], errors="coerce")

            numeric_columns = {
                "warehouses_df": {
                    "float": ["latitude", "longitude", "storage_cost"],
                    "int": ["capacity", "current_stock"],
                },
                "sales_df": {
                    "float": ["delivery_latitude", "delivery_longitude"],
                    "int": ["quantity"],
                },
                "warehouse_product_inventory_df": {
                    "int": ["stock_quantity"],
                },
            }

            for df_name, type_dict in numeric_columns.items():
                df = getattr(self, df_name)
                if df is None:
                    continue

                for dtype, columns in type_dict.items():
                    for col in columns:
                        if col in df.columns:
                            df[col] = pd.to_numeric(df[col], errors="coerce")
                            if dtype == "int":
                                # Keep missing values as zero for compatibility with
                                # the original processing behavior. Validation below
                                # catches invalid SKU inventory values if they remain.
                                df[col] = df[col].fillna(0).astype(int)
                            else:
                                df[col] = df[col].fillna(0.0).astype(float)

            if self.sales_df is not None and "date" in self.sales_df.columns:
                self.sales_df = self.sales_df.sort_values(
                    "date", ascending=False
                )

            self.add_audit_columns()
            self.logger.info("Data processed successfully")
        except Exception as e:
            self.logger.error(f"Error processing data: {str(e)}")
            raise

    def validate_sku_inventory(self) -> bool:
        """Validate warehouse-level inventory for each product SKU."""
        inventory = self.warehouse_product_inventory_df

        required_columns = [
            "warehouse_id",
            "product_id",
            "stock_quantity",
        ]

        if inventory is None:
            self.logger.error("SKU inventory dataset is missing")
            return False

        missing_columns = [
            col for col in required_columns
            if col not in inventory.columns
        ]

        if missing_columns:
            self.logger.error(
                f"Missing SKU inventory columns: {missing_columns}"
            )
            return False

        if inventory[required_columns].isnull().any().any():
            self.logger.error("Null values found in SKU inventory")
            return False

        if inventory.duplicated(
            subset=["warehouse_id", "product_id"]
        ).any():
            self.logger.error("Duplicate warehouse-product records")
            return False

        stock = pd.to_numeric(
            inventory["stock_quantity"],
            errors="coerce",
        )

        if stock.isnull().any() or not np.isfinite(stock).all():
            self.logger.error("Invalid stock quantities found")
            return False

        if (stock < 0).any():
            self.logger.error("Negative stock quantities found")
            return False

        if (stock % 1 != 0).any():
            self.logger.error("Stock quantities must be whole numbers")
            return False

        if self.warehouses_df is None or self.products_df is None:
            self.logger.error("Warehouse or product master data is missing")
            return False

        warehouse_ids = set(self.warehouses_df["warehouse_id"])
        product_ids = set(self.products_df["product_id"])

        if not set(inventory["warehouse_id"]).issubset(warehouse_ids):
            self.logger.error("Unknown warehouse IDs in SKU inventory")
            return False

        if not set(inventory["product_id"]).issubset(product_ids):
            self.logger.error("Unknown product IDs in SKU inventory")
            return False

        warehouse_totals = (
            inventory.assign(stock_quantity=stock)
            .groupby("warehouse_id")["stock_quantity"]
            .sum()
        )

        expected_totals = (
            self.warehouses_df.set_index("warehouse_id")["current_stock"]
        )

        if set(warehouse_totals.index) != set(expected_totals.index):
            self.logger.error("Warehouse inventory records are incomplete")
            return False

        if not warehouse_totals.sort_index().equals(
            expected_totals.sort_index()
        ):
            self.logger.error(
                "SKU inventory does not reconcile with warehouse stock"
            )
            return False

        self.logger.info("SKU inventory validation passed")
        return True


    def validate_business_rules(self) -> bool:
        """Validate supply-chain business constraints and master-data references."""

        try:
            w = self.warehouses_df
            p = self.products_df
            s = self.sales_df
            sup = self.suppliers_df
            t = self.transport_df
            inv = self.warehouse_product_inventory_df

            checks = {
                "Warehouse capacity positive":
                    (w["capacity"] > 0).all(),

                "Warehouse stock non-negative":
                    (w["current_stock"] >= 0).all(),

                "Warehouse stock within capacity":
                    (w["current_stock"] <= w["capacity"]).all(),

                "Product cost non-negative":
                    (p["unit_cost"] >= 0).all(),

                "Product reorder point non-negative":
                    (p["reorder_point"] >= 0).all(),

                "Minimum order quantity positive":
                    (p["min_order_qty"] > 0).all(),

                "Lead time non-negative":
                    (p["lead_time_days"] >= 0).all(),

                "Sales quantity positive":
                    (s["quantity"] > 0).all(),

                "Supplier reliability in 0-100":
                    sup["reliability_score"].between(0, 100).all(),

                "Supplier lead-time reliability in 0-100":
                    sup["lead_time_reliability"].between(0, 100).all(),

                "Supplier quality in 0-100":
                    sup["quality_score"].between(0, 100).all(),

                "Transport cost non-negative":
                    (t["cost_per_mile"] >= 0).all(),

                "Transport time non-negative":
                    (t["transit_time_days"] >= 0).all(),
            }

            # SKU inventory is optional for non-CSV input sources.
            if inv is not None:
                checks.update({
                    "SKU stock non-negative":
                        (inv["stock_quantity"] >= 0).all(),

                    "Valid warehouse references":
                        set(inv["warehouse_id"]).issubset(
                            set(w["warehouse_id"])
                        ),

                    "Valid SKU product references":
                        set(inv["product_id"]).issubset(
                            set(p["product_id"])
                        ),
                })

            checks.update({
                "Valid product references":
                    set(s["product_id"]).issubset(
                        set(p["product_id"])
                    ),

                "Valid supplier references":
                    set(p["supplier_id"]).issubset(
                        set(sup["supplier_id"])
                    ),
            })

            failed_checks = [
                name for name, passed in checks.items()
                if not passed
            ]

            for name, passed in checks.items():
                status = "PASS" if passed else "FAIL"
                self.logger.info(f"[{status}] {name}")

            if failed_checks:
                self.logger.error(
                    f"Business-rule validation failed: {failed_checks}"
                )
                return False

            self.logger.info(
                f"Business-rule validation passed: "
                f"{len(checks)}/{len(checks)} checks"
            )

            return True

        except Exception as e:
            self.logger.error(
                f"Business-rule validation error: {str(e)}"
            )
            return False


    def validate_data(self) -> bool:
        """Validate required columns, coordinates, and product references."""
        try:
            required_columns = {
                "warehouses_df": [
                    "warehouse_id", "name", "capacity", "current_stock",
                    "location", "storage_cost", "latitude", "longitude",
                ],
                "sales_df": [
                    "order_id", "date", "product_id", "quantity",
                    "delivery_deadline", "status", "delivery_latitude",
                    "delivery_longitude",
                ],
                "products_df": [
                    "product_id", "product_name", "reorder_point",
                    "min_order_qty", "supplier_id",
                ],
                "suppliers_df": [
                    "supplier_id", "supplier_name", "reliability_score",
                    "lead_time_reliability", "quality_score",
                ],
                "transport_df": [
                    "origin_region", "destination_region", "cost_per_mile",
                ],
            }

            for df_name, columns in required_columns.items():
                df = getattr(self, df_name)
                if df is None:
                    self.logger.error(f"DataFrame {df_name} is not loaded")
                    return False

                missing_cols = [
                    col for col in columns if col not in df.columns
                ]
                if missing_cols:
                    self.logger.error(
                        f"Missing columns in {df_name}: {missing_cols}"
                    )
                    return False

            # Check warehouse coordinates.
            invalid_lat = self.warehouses_df[
                (self.warehouses_df["latitude"] < -90)
                | (self.warehouses_df["latitude"] > 90)
            ]
            if not invalid_lat.empty:
                self.logger.error("Invalid warehouse latitudes found")
                return False

            invalid_lon = self.warehouses_df[
                (self.warehouses_df["longitude"] < -180)
                | (self.warehouses_df["longitude"] > 180)
            ]
            if not invalid_lon.empty:
                self.logger.error("Invalid warehouse longitudes found")
                return False

            # Check customer delivery coordinates.
            invalid_delivery_lat = self.sales_df[
                (self.sales_df["delivery_latitude"] < -90)
                | (self.sales_df["delivery_latitude"] > 90)
            ]
            if not invalid_delivery_lat.empty:
                self.logger.error("Invalid delivery latitudes found")
                return False

            invalid_delivery_lon = self.sales_df[
                (self.sales_df["delivery_longitude"] < -180)
                | (self.sales_df["delivery_longitude"] > 180)
            ]
            if not invalid_delivery_lon.empty:
                self.logger.error("Invalid delivery longitudes found")
                return False

            # Every order must reference a product in the product master.
            order_product_ids = set(self.sales_df["product_id"].dropna())
            product_ids = set(self.products_df["product_id"].dropna())

            if not order_product_ids.issubset(product_ids):
                unknown_ids = order_product_ids - product_ids
                self.logger.error(
                    f"Orders contain unknown product IDs: {unknown_ids}"
                )
                return False

            # SKU inventory is available for the sample CSV data. For other
            # input sources, preserve compatibility if no SKU inventory was
            # provided; SKU-specific functions will report no data.
            if self.warehouse_product_inventory_df is not None:
                if not self.validate_sku_inventory():
                    return False
            else:
                self.logger.warning(
                    "SKU inventory dataset not supplied; "
                    "SKU-level validation skipped"
                )


            if not self.validate_business_rules():
                return False

            return True

        except Exception as e:
            self.logger.error(f"Data validation error: {str(e)}")
            return False

    def load_uploaded_files(self, uploaded_files):
        """Load data from user-uploaded files."""
        try:
            self.warehouses_df = pd.read_csv(uploaded_files["warehouses"])
            self.sales_df = pd.read_csv(uploaded_files["sales"])
            self.products_df = pd.read_csv(uploaded_files["products"])
            self.suppliers_df = pd.read_csv(uploaded_files["suppliers"])
            self.transport_df = pd.read_csv(uploaded_files["transport"])

            # Optional SKU inventory upload; absent file remains None.
            if "warehouse_product_inventory" in uploaded_files:
                self.warehouse_product_inventory_df = pd.read_csv(
                    uploaded_files["warehouse_product_inventory"]
                )

            self.process_data()
            self.logger.info("Uploaded files loaded successfully")
        except Exception as e:
            self.logger.error(f"Error loading uploaded files: {str(e)}")
            raise

    def load_from_database(self, db_config):
        """Load data from a SQL database."""
        try:
            if db_config["type"] == "PostgreSQL":
                conn_string = (
                    f"postgresql://{db_config['username']}:{db_config['password']}"
                    f"@{db_config['host']}:{db_config['port']}/{db_config['database']}"
                )
            elif db_config["type"] == "MySQL":
                conn_string = (
                    f"mysql+pymysql://{db_config['username']}:{db_config['password']}"
                    f"@{db_config['host']}:{db_config['port']}/{db_config['database']}"
                )
            else:
                raise ValueError(
                    f"Unsupported database type: {db_config['type']}"
                )

            self.warehouses_df = pd.read_sql(
                "SELECT * FROM warehouses", conn_string
            )
            self.sales_df = pd.read_sql("SELECT * FROM sales", conn_string)
            self.products_df = pd.read_sql(
                "SELECT * FROM products", conn_string
            )
            self.suppliers_df = pd.read_sql(
                "SELECT * FROM suppliers", conn_string
            )
            self.transport_df = pd.read_sql(
                "SELECT * FROM transport", conn_string
            )

            # Optional SKU-level table.
            try:
                self.warehouse_product_inventory_df = pd.read_sql(
                    "SELECT * FROM warehouse_product_inventory",
                    conn_string,
                )
            except Exception:
                self.warehouse_product_inventory_df = None

            self.process_data()
            self.logger.info("Database data loaded successfully")
        except Exception as e:
            self.logger.error(f"Error loading from database: {str(e)}")
            raise

    def load_from_sqlite(self, sqlite_file):
        """Load data from an SQLite database."""
        try:
            conn = sqlite3.connect(sqlite_file.name)
            try:
                self.warehouses_df = pd.read_sql(
                    "SELECT * FROM warehouses", conn
                )
                self.sales_df = pd.read_sql("SELECT * FROM sales", conn)
                self.products_df = pd.read_sql(
                    "SELECT * FROM products", conn
                )
                self.suppliers_df = pd.read_sql(
                    "SELECT * FROM suppliers", conn
                )
                self.transport_df = pd.read_sql(
                    "SELECT * FROM transport", conn
                )

                try:
                    self.warehouse_product_inventory_df = pd.read_sql(
                        "SELECT * FROM warehouse_product_inventory",
                        conn,
                    )
                except Exception:
                    self.warehouse_product_inventory_df = None
            finally:
                conn.close()

            self.process_data()
            self.logger.info("SQLite data loaded successfully")
        except Exception as e:
            self.logger.error(f"Error loading from SQLite: {str(e)}")
            raise

    def add_audit_columns(self):
        """Add audit columns to loaded dataframes."""
        dataframes = [
            self.warehouses_df,
            self.sales_df,
            self.products_df,
            self.suppliers_df,
            self.transport_df,
        ]

        for df in dataframes:
            if df is not None:
                df["last_modified_by"] = self.current_user
                df["last_modified_at"] = self.current_datetime

    def get_current_inventory_status(self) -> pd.DataFrame:
        """Return aggregate inventory levels across warehouses."""
        return self.warehouses_df[
            [
                "warehouse_id", "name", "capacity", "current_stock",
                "storage_cost", "last_updated",
            ]
        ]

    def get_product_inventory(
        self, product_id: Optional[str] = None
    ) -> pd.DataFrame:
        """Return warehouse-level SKU inventory, optionally for one product."""
        if self.warehouse_product_inventory_df is None:
            return pd.DataFrame(
                columns=["warehouse_id", "product_id", "stock_quantity"]
            )

        inventory = self.warehouse_product_inventory_df.copy()
        if product_id is not None:
            inventory = inventory[
                inventory["product_id"] == product_id
            ]
        return inventory

    def get_pending_orders(self, current_date: str) -> pd.DataFrame:
        """Return orders placed by current_date with future deadlines."""
        current_date = pd.to_datetime(current_date)
        return self.sales_df[
            (self.sales_df["delivery_deadline"] >= current_date)
            & (self.sales_df["date"] <= current_date)
        ]

    def get_urgent_orders(self, days_threshold: int = 2) -> pd.DataFrame:
        """Return orders whose deadline is within the threshold."""
        current_date = pd.to_datetime(self.current_datetime)
        urgent_mask = (
            self.sales_df["delivery_deadline"] - current_date
        ).dt.days <= days_threshold
        return self.sales_df[urgent_mask].sort_values(
            "delivery_deadline"
        )

    def get_order_history(
        self, current_date: str, days_back: int = 7
    ) -> pd.DataFrame:
        """Return recent orders with readable order-age labels."""
        current_date = pd.to_datetime(current_date)
        start_date = current_date - pd.Timedelta(days=days_back)

        history = self.sales_df[
            (self.sales_df["date"] >= start_date)
            & (self.sales_df["date"] <= current_date)
        ].copy()

        if history.empty:
            return history

        history.loc[:, "status"] = history["date"].apply(
            lambda x: "Delivered"
            if pd.to_datetime(x) < current_date
            else "In Progress"
        )

        time_diff = (
            current_date - pd.to_datetime(history["date"])
        ).dt.total_seconds() / 3600

        history.loc[:, "time_since_order"] = time_diff.apply(
            lambda x: f"{int(x)} hours ago"
            if x < 24
            else f"{int(x / 24)} days ago"
        )

        return history.sort_values("date", ascending=False)

    def get_warehouse_utilization(self) -> Dict:
        """Calculate aggregate stock utilization for each warehouse."""
        utilization = {}

        for _, warehouse in self.warehouses_df.iterrows():
            capacity = warehouse["capacity"]
            current_stock = warehouse["current_stock"]

            util_percent = (
                current_stock / capacity * 100
                if capacity > 0
                else 0.0
            )

            utilization[warehouse["warehouse_id"]] = {
                "name": warehouse["name"],
                "utilization": util_percent,
                "available_capacity": capacity - current_stock,
                "location": warehouse["location"],
            }

        return utilization

    def get_supplier_performance(self) -> pd.DataFrame:
        """Return supplier performance metrics."""
        return self.suppliers_df[
            [
                "supplier_id", "supplier_name", "reliability_score",
                "lead_time_reliability", "quality_score",
            ]
        ]

    def calculate_reorder_needs(self) -> pd.DataFrame:
        """Identify products whose total SKU stock is at/below reorder point."""
        columns = [
            "product_id", "product_name", "current_stock",
            "reorder_point", "min_order_qty", "supplier_id",
        ]

        if self.warehouse_product_inventory_df is None:
            self.logger.warning(
                "SKU inventory is unavailable; cannot calculate "
                "product-specific reorder needs"
            )
            return pd.DataFrame(columns=columns)

        stock_by_product = (
            self.warehouse_product_inventory_df
            .groupby("product_id")["stock_quantity"]
            .sum()
        )

        reorder_needs = []

        for _, product in self.products_df.iterrows():
            product_id = product["product_id"]
            total_stock = int(stock_by_product.get(product_id, 0))
            reorder_point = product["reorder_point"]

            if total_stock <= reorder_point:
                reorder_needs.append(
                    {
                        "product_id": product_id,
                        "product_name": product["product_name"],
                        "current_stock": total_stock,
                        "reorder_point": reorder_point,
                        "min_order_qty": product["min_order_qty"],
                        "supplier_id": product["supplier_id"],
                    }
                )

        return pd.DataFrame(reorder_needs, columns=columns)

    def get_transport_costs(
        self, origin: str, destination: str
    ) -> Optional[float]:
        """Return cost per mile for a route, or None if not found."""
        route = self.transport_df[
            (self.transport_df["origin_region"] == origin)
            & (self.transport_df["destination_region"] == destination)
        ]
        return (
            route["cost_per_mile"].iloc[0]
            if not route.empty
            else None
        )
