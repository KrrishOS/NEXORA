
<div align="center">

# NEXORA

### Supply Chain Intelligence & Inventory Optimization

**Turning supply chain data into smarter operational decisions.**

A data-driven dashboard for multi-warehouse inventory allocation, demand forecasting, supplier performance analysis, and logistics optimization.

[![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://streamlit.io/)
[![Pandas](https://img.shields.io/badge/Pandas-150458?style=for-the-badge&logo=pandas&logoColor=white)](https://pandas.pydata.org/)
[![Plotly](https://img.shields.io/badge/Plotly-3F4F75?style=for-the-badge&logo=plotly&logoColor=white)](https://plotly.com/)
[![Prophet](https://img.shields.io/badge/Prophet-Forecasting-0066CC?style=for-the-badge)](https://facebook.github.io/prophet/)
[![License](https://img.shields.io/badge/License-GPL--3.0-blue?style=for-the-badge)](LICENSE)

</div>

---

## Overview

NEXORA is a supply chain analytics and inventory optimization platform designed to support data-driven logistics and operational decision-making.

Managing inventory across multiple warehouses involves balancing stock availability, transportation costs, delivery priorities, and storage constraints. NEXORA brings these considerations together through an interactive dashboard that processes operational data and generates analytical insights and allocation recommendations.

The project explores the application of data analytics, forecasting, optimization algorithms, and visualization techniques to real-world supply chain challenges.

## Features

### Inventory Allocation & Optimization
- Greedy-based inventory allocation across multiple warehouses.
- Warehouse selection based on geographic distance and inventory availability.
- Transportation and storage cost considerations.
- Automated allocation planning for pending orders.
- Haversine distance calculation for geographic optimization.

### Demand Forecasting
- Time-series forecasting using Facebook Prophet.
- Historical demand trend analysis.
- Weekly and yearly seasonality modeling.
- Forecast visualization with uncertainty intervals.
- Model evaluation using MAE, RMSE, and MAPE.

### Supplier Performance Analytics
- Supplier reliability analysis.
- Lead-time performance monitoring.
- Quality and operational metric evaluation.
- Supplier comparison and scorecard visualization.

### Logistics Visualization
- Interactive geographic warehouse visualization.
- Delivery location and allocation route mapping.
- Operational charts and performance summaries.
- Data exploration through interactive Plotly dashboards.

### Data Management
- CSV-based data ingestion.
- Support for custom dataset uploads.
- Database connectivity through SQLAlchemy.
- SQLite, PostgreSQL, and MySQL integration.

## Technology Stack

| Category | Technologies |
|---|---|
| Programming Language | Python |
| Dashboard Framework | Streamlit |
| Data Processing | Pandas, NumPy |
| Allocation Algorithm | Greedy Optimization |
| Geographic Calculation | Haversine Formula |
| Demand Forecasting | Facebook Prophet |
| Model Evaluation | Scikit-learn |
| Visualization | Plotly, Folium |
| Database | SQLite, PostgreSQL, MySQL |
| Database Abstraction | SQLAlchemy |

## System Workflow

```mermaid
flowchart TD
    A[Operational Data] --> B[Data Ingestion]
    B --> C[Data Validation and Processing]
    C --> D[Inventory and Order Analysis]
    C --> E[Historical Demand Analysis]
    C --> F[Supplier Performance Analysis]

    D --> G[Greedy Allocation Engine]
    E --> H[Prophet Forecasting Model]
    F --> I[Supplier Scorecards]

    G --> J[Interactive Dashboard]
    H --> J
    I --> J

    J --> K[Visualizations and Allocation Results]
    K --> L[Operational Insights and Exportable Outputs]
```

## Engineering Approach

### Greedy Allocation

The allocation engine uses a greedy strategy to assign orders to suitable warehouses based on inventory availability, geographic distance, and cost considerations.

At each allocation step, the algorithm selects a favorable available option according to its decision criteria.

This approach offers:
- Fast allocation for practical warehouse scenarios.
- Transparent and interpretable decision logic.
- Straightforward implementation and debugging.

A greedy approach does not guarantee a globally optimal allocation for every possible dataset. Its effectiveness depends on the allocation criteria, constraints, and order of decisions.

### Demand Forecasting

Prophet models historical demand using trend, seasonality, and optional event or holiday effects.

The forecasting workflow generates future demand estimates and uncertainty intervals that can support inventory planning and operational analysis.

Forecast accuracy is evaluated using appropriate error metrics rather than assuming that model predictions are always reliable.

### Interactive Analytics

Streamlit provides a unified interface for data ingestion, analysis, visualization, and operational exploration.

Plotly and geographic visualization tools help translate analytical results into information that can be interpreted by supply chain and logistics users.

## Project Documentation

| Document | Description |
|---|---|
| [Product Requirements](docs/PRD.md) | Product objectives, requirements, and user stories |
| [Architecture](docs/ARCHITECTURE.md) | System design and component architecture |
| [Engineering Decisions](docs/DECISIONS.md) | Technical choices and their rationale |
| [Setup Guide](docs/SETUP.md) | Local environment and database configuration |

## Getting Started

### Prerequisites

- Python 3.9 or later, subject to dependency compatibility.
- Git.
- A supported operating system with Python environment support.

### Installation

Clone the repository:

```bash
git clone https://github.com/KrrishOS/NEXORA.git
cd NEXORA
```

Create a virtual environment:

```bash
python -m venv .venv
```

Activate the environment.

**Linux / macOS**

```bash
source .venv/bin/activate
```

**Windows**

```powershell
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Launch the dashboard:

```bash
streamlit run app.py
```

The application should open in your default browser.

For database configuration and additional setup instructions, refer to [docs/SETUP.md](docs/SETUP.md).

## Future Development

Potential improvements include:

- Forecast-driven inventory replenishment.
- Historical allocation tracking and audit trails.
- Advanced inventory optimization using mathematical programming.
- Supplier risk scoring and risk-based sourcing recommendations.
- Scenario analysis and operational cost comparisons.
- Improved forecasting evaluation and model benchmarking.
- Automated data quality checks and reporting.
- Integration with additional supply chain data sources.

## Project Background & Attribution

NEXORA is a modified and extended fork of the original **LogiTrack** project.

Original Project: [LogiTrack](https://github.com/tanisheesh)

Original Author: [Tanish Poddar](https://github.com/tanisheesh)

NEXORA retains the original project's applicable licensing and attribution requirements. The project is distributed under the GPL-3.0 license, subject to the repository's existing license and copyright notices.

## Author

**Krrish Koulia**

GitHub: [KrrishOS](https://github.com/KrrishOS)

Project Repository: [NEXORA](https://github.com/KrrishOS/NEXORA)

---

<div align="center">

**NEXORA**

*Exploring intelligent, data-driven supply chain operations.*

</div>
