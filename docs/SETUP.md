# Local Setup — NEXORA

> This guide explains how to run NEXORA locally or self-host it.
> The application includes sample data for testing and demonstration.

---

## Prerequisites

- Python 3.9+
- pip
- Git
- A C++ compiler if required by the Prophet forecasting dependency

### Prophet installation note

Prophet may require a C++ toolchain during installation.

- **Windows:** [Microsoft C++ Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/)
- **macOS:** Xcode Command Line Tools (`xcode-select --install`)
- **Linux:** GCC and G++ are commonly available through the system package manager.

If Prophet installation fails, forecasting functionality may be unavailable. Other application modules may still work, depending on their imports and dependencies.

---

## 1. Clone and install

```bash
git clone https://github.com/KrrishOS/NEXORA.git
cd NEXORA

python -m venv .venv
```

### Activate the virtual environment

**Linux / macOS (Bash):**

```bash
source .venv/bin/activate
```

**Linux (Fish shell):**

```fish
source .venv/bin/activate.fish
```

**Windows:**

```powershell
.venv\Scripts\activate
```

Install dependencies:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

---

## 2. Configuration

NEXORA can be run using its available sample-data functionality without configuring external services.

For database connection mode, connection details are provided through the application's interface.

Typical database connection parameters include:

| Field | Description |
|---|---|
| Host | Database server hostname or IP |
| Port | PostgreSQL: `5432`, MySQL: `3306` |
| Database | Database name |
| Username | Database account |
| Password | Database account password |

Only connect to databases you are authorized to access.

---

## 3. Data setup

NEXORA supports inventory and logistics data workflows.

Depending on the selected data source and application functionality, data may be supplied through bundled sample datasets, CSV uploads, or database connections.

Before uploading your own data, verify that its columns and formats match the schemas expected by the relevant application modules.

The application uses SQLite for its local database functionality. The configured database path is:

```text
data/nexora.db
```

The database initialization behavior depends on the application's database manager implementation.

---

## 4. Run locally

With the virtual environment activated:

```bash
python -m streamlit run app.py
```

The application will normally be available at:

[http://localhost:8501](http://localhost:8501)

Select the appropriate data source in the application's interface to begin using the available inventory and supply-chain features.

---

## 5. Deployment

### Streamlit Community Cloud

1. Push the NEXORA repository to GitHub.
2. Visit [Streamlit Community Cloud](https://share.streamlit.io/).
3. Create a new application.
4. Select the `KrrishOS/NEXORA` repository.
5. Set the branch to `main`.
6. Set the application entry point to `app.py`.
7. Configure any required dependencies or secrets.
8. Deploy the application.

Deployment requirements may vary depending on the dependencies and database features used.

### Local or self-hosted deployment

Run NEXORA using Streamlit:

```bash
python -m streamlit run app.py
```

For production environments, consider configuring a reverse proxy, HTTPS, access controls, database backups, and appropriate security settings.

Streamlit uses port `8501` by default.

---

## 6. Troubleshooting

### pip is unavailable

Verify that the virtual environment is activated:

```bash
python --version
python -m pip --version
```

If pip is missing, try:

```bash
python -m ensurepip --upgrade
```

### Dependency installation fails

Check your internet connection and Python version. Some dependencies may require compatible Python versions or additional system packages.

### Database connection fails

Verify the database hostname, port, credentials, network access, and firewall rules.

### SQLite database is locked

SQLite supports concurrent readers but has limitations around concurrent writes. Multiple application instances sharing one database file may encounter locking issues.

For multi-user or production workloads, consider an appropriate server-based database.

---

## Original Project Attribution

NEXORA is a modified and extended version of the original LogiTrack project.

Original developer:

**Tanish Poddar**

- Website: [tanisheesh.in](https://tanisheesh.in)
- LinkedIn: [linkedin.com/in/tanisheesh](https://linkedin.com/in/tanisheesh)
- GitHub: [github.com/tanisheesh](https://github.com/tanisheesh)

NEXORA's modifications and extensions are maintained by [KrrishOS](https://github.com/KrrishOS).

Refer to the repository's license for applicable licensing and redistribution terms.
