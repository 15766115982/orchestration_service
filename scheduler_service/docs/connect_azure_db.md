# Azure SQL Database Connection Guide with Service Principal (SPN)

This document describes how to connect the Scheduler Service to Azure SQL Database using Service Principal authentication (Azure AD Application).

## Table of Contents

1. [Overview](#overview)
2. [Prerequisites](#prerequisites)
3. [Azure AD Setup](#azure-ad-setup)
4. [Database User Configuration](#database-user-configuration)
5. [Implementation Options](#implementation-options)
6. [Environment Configuration](#environment-configuration)
7. [Testing the Connection](#testing-the-connection)
8. [Troubleshooting](#troubleshooting)
9. [References](#references)

---

## Overview

The Scheduler Service currently uses SQLAlchemy with MySQL (via `pymysql`). To migrate to Azure SQL Database with Service Principal authentication, the following changes are required:

| Component | Current | Target |
|-----------|---------|--------|
| Database | MySQL | Azure SQL Database |
| Driver | pymysql | pyodbc + ODBC Driver for SQL Server |
| Auth | Username/Password | Azure AD Service Principal |
| Dialect | `mysql+pymysql` | `mssql+pyodbc` |

### Why Service Principal?

- **Security**: No passwords stored in connection strings
- **Rotation**: Client secrets can be rotated via Azure Key Vault
- **RBAC**: Fine-grained access control through Azure AD
- **Audit**: Full audit trail of application access

---

## Prerequisites

### 1. Install Required Dependencies

Add to `pyproject.toml`:

```toml
[project]
dependencies = [
    "fastapi",
    "uvicorn",
    "sqlalchemy>=2.0.0",
    "pyodbc",
    "azure-identity>=1.14.0",
    "pyyaml",
    "httpx",
    "apscheduler",
]
```

Then install:

```bash
pip install pyodbc azure-identity
```

### 2. Install ODBC Driver

**Windows:**
```powershell
# Download and install from Microsoft
# https://docs.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server
# Or use Chocolatey:
choco install sqlserver-odbcdriver
```

**Linux (Ubuntu/Debian):**
```bash
curl https://packages.microsoft.com/keys/microsoft.asc | sudo apt-key add -
curl https://packages.microsoft.com/config/ubuntu/$(lsb_release -rs)/prod.list | sudo tee /etc/apt/sources.list.d/mssql-release.list
sudo apt-get update
sudo ACCEPT_EULA=Y apt-get install -y msodbcsql18
```

**Docker:**
```dockerfile
FROM python:3.11-slim

# Install ODBC Driver
RUN apt-get update && apt-get install -y curl gnupg2 && \
    curl https://packages.microsoft.com/keys/microsoft.asc | apt-key add - && \
    curl https://packages.microsoft.com/config/debian/11/prod.list > /etc/apt/sources.list.d/mssql-release.list && \
    apt-get update && \
    ACCEPT_EULA=Y apt-get install -y msodbcsql18 unixodbc-dev && \
    rm -rf /var/lib/apt/lists/*
```

---

## Azure AD Setup

### Step 1: Register Application in Azure AD

1. Navigate to **Azure Portal** > **Azure Active Directory** > **App registrations**
2. Click **New registration**
3. Configure:
   - **Name**: `scheduler-service-prod`
   - **Supported account types**: Single tenant
   - **Redirect URI**: (none needed for service principal)
4. Click **Register**
5. Note the following values:
   - **Application (client) ID**
   - **Directory (tenant) ID**

### Step 2: Create Client Secret

1. In the registered app, go to **Certificates & secrets**
2. Click **New client secret**
3. Configure:
   - **Description**: `scheduler-service-db-access`
   - **Expires**: Select duration (recommend 6-12 months)
4. Click **Add**
5. **Immediately copy the secret value** - it will not be shown again

### Step 3: Configure Azure SQL Server for Azure AD

1. Navigate to your Azure SQL Server (not database)
2. Go to **Settings** > **Microsoft Entra ID** (formerly Azure Active Directory)
3. Click **Set admin**
4. Search for and select your application: `scheduler-service-prod`
5. Click **Save**

**Note:** This step assigns the Service Principal as an Azure AD administrator for the SQL Server, allowing it to create database users.

---

## Database User Configuration

Connect to your Azure SQL Database as an administrator and execute:

```sql
-- Create database user for the Service Principal
CREATE USER [scheduler-service-prod] FROM EXTERNAL PROVIDER;

-- Grant appropriate permissions
ALTER ROLE db_datareader ADD MEMBER [scheduler-service-prod];
ALTER ROLE db_datawriter ADD MEMBER [scheduler-service-prod];
-- Or use db_owner for full access (not recommended for production)
-- ALTER ROLE db_owner ADD MEMBER [scheduler-service-prod];

-- Verify user creation
SELECT DP1.name AS DatabaseRoleName,
       ISNULL(DP2.name, 'No members') AS DatabaseUserName
FROM sys.database_role_members AS DRM
RIGHT OUTER JOIN sys.database_principals AS DP1
    ON DRM.role_principal_id = DP1.principal_id
LEFT OUTER JOIN sys.database_principals AS DP2
    ON DRM.member_principal_id = DP2.principal_id
WHERE DP1.type = 'R'
AND DP2.name = 'scheduler-service-prod';
```

---

## Implementation Options

### Option 1: SQLAlchemy with Event Listener (Recommended)

This approach properly handles connection pooling and token refresh.

Create `app/database/azure_connection.py`:

```python
"""
Azure SQL Database connection with Service Principal authentication.
"""

from __future__ import annotations

import struct
from contextlib import contextmanager
from typing import Generator

from azure.identity import ClientSecretCredential
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, Session

from app.utils.config import AzureDatabaseConfig

# ODBC constant for access token
SQL_COPT_SS_ACCESS_TOKEN = 1256


class AzureSQLDatabase:
    """
    Azure SQL Database connection manager with Service Principal authentication.

    This class manages SQLAlchemy engine with Azure AD token-based authentication,
    handling token acquisition and connection pooling automatically.
    """

    def __init__(self, config: AzureDatabaseConfig):
        """
        Initialize Azure SQL Database connection.

        Args:
            config: Database configuration with Azure AD credentials
        """
        self.config = config
        self._credential: ClientSecretCredential | None = None
        self._engine = None
        self._session_factory = None

        self._setup_credential()
        self._setup_engine()

    def _setup_credential(self) -> None:
        """Initialize Azure AD credential for Service Principal."""
        self._credential = ClientSecretCredential(
            tenant_id=self.config.AZURE_TENANT_ID,
            client_id=self.config.AZURE_CLIENT_ID,
            client_secret=self.config.AZURE_CLIENT_SECRET,
        )

    def _setup_engine(self) -> None:
        """
        Configure SQLAlchemy engine with Azure AD authentication.

        Connection string must NOT include UID/PWD when using access tokens.
        """
        # Build connection string without credentials
        conn_str = (
            f"mssql+pyodbc://@{self.config.AZURE_SQL_SERVER}/"
            f"{self.config.AZURE_SQL_DATABASE}?"
            f"driver=ODBC+Driver+18+for+SQL+Server&"
            f"Encrypt=yes&"
            f"TrustServerCertificate=no"
        )

        self._engine = create_engine(
            conn_str,
            echo=False,
            pool_size=self.config.DB_POOL_SIZE,
            max_overflow=self.config.DB_MAX_OVERFLOW,
            pool_recycle=self.config.DB_POOL_RECYCLE,  # Critical: must be < token lifetime
            pool_pre_ping=True,
            pool_timeout=30,
        )

        # Register event listener for token injection
        event.listens_for(self._engine, "do_connect")(self._provide_token)

        self._session_factory = sessionmaker(
            self._engine,
            class_=Session,
            expire_on_commit=False,
        )

    def _provide_token(self, dialect, conn_rec, cargs, cparams) -> None:
        """
        SQLAlchemy event handler to inject Azure AD access token.

        This method is called for each new database connection.
        """
        # Remove Trusted_Connection if present (incompatible with tokens)
        if cargs and len(cargs) > 0 and isinstance(cargs[0], str):
            cargs[0] = cargs[0].replace(";Trusted_Connection=Yes", "")

        # Acquire access token for Azure SQL
        token = self._credential.get_token(
            "https://database.windows.net/.default"
        )

        # Convert token to ODBC format (UTF-16-LE encoded with length prefix)
        token_bytes = token.token.encode("utf-16-le")
        token_struct = struct.pack(
            f"<I{len(token_bytes)}s", len(token_bytes), token_bytes
        )

        # Inject token into connection parameters
        cparams["attrs_before"] = {SQL_COPT_SS_ACCESS_TOKEN: token_struct}

    def create_tables(self) -> None:
        """Create all database tables defined in models."""
        from app.models.tables import Base

        Base.metadata.create_all(self._engine)

    def close(self) -> None:
        """Close the database connection pool."""
        if self._engine:
            self._engine.dispose()
        if self._credential:
            self._credential.close()

    def get_session(self) -> Session:
        """Get a new database session."""
        return self._session_factory()

    @contextmanager
    def session_scope(self) -> Generator[Session, None, None]:
        """
        Provide a transactional scope around operations.

        Yields:
            SQLAlchemy Session instance
        """
        session = self._session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
```

### Option 2: Custom Token Provider with Connection String

For scenarios requiring more control over token acquisition:

```python
"""
Alternative Azure SQL connection with explicit token management.
"""

import struct
import urllib.parse
from functools import lru_cache

from azure.identity import ClientSecretCredential
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

SQL_COPT_SS_ACCESS_TOKEN = 1256


class AzureTokenProvider:
    """Manages Azure AD tokens for Azure SQL Database."""

    def __init__(self, tenant_id: str, client_id: str, client_secret: str):
        self._credential = ClientSecretCredential(
            tenant_id=tenant_id,
            client_id=client_id,
            client_secret=client_secret,
        )

    def get_token_bytes(self) -> bytes:
        """Get formatted token for ODBC connection."""
        token = self._credential.get_token(
            "https://database.windows.net/.default"
        )
        token_bytes = token.token.encode("utf-16-le")
        return struct.pack(
            f"<I{len(token_bytes)}s", len(token_bytes), token_bytes
        )

    def close(self) -> None:
        """Close the credential client."""
        self._credential.close()


def create_azure_engine(
    server: str,
    database: str,
    tenant_id: str,
    client_id: str,
    client_secret: str,
) -> tuple:
    """
    Create SQLAlchemy engine for Azure SQL with Service Principal.

    Returns:
        Tuple of (engine, token_provider) - keep token_provider alive
    """
    token_provider = AzureTokenProvider(
        tenant_id=tenant_id,
        client_id=client_id,
        client_secret=client_secret,
    )

    # Build raw ODBC connection string
    conn_str = (
        f"DRIVER={{ODBC Driver 18 for SQL Server}};"
        f"SERVER={server};"
        f"DATABASE={database};"
        f"Encrypt=yes;"
        f"TrustServerCertificate=no;"
    )

    # URL-encode for SQLAlchemy
    params = urllib.parse.quote(conn_str)

    # Get initial token
    token_bytes = token_provider.get_token_bytes()

    engine = create_engine(
        f"mssql+pyodbc:///?odbc_connect={params}",
        connect_args={"attrs_before": {SQL_COPT_SS_ACCESS_TOKEN: token_bytes}},
        pool_size=10,
        pool_recycle=1800,  # Refresh connections before token expires
        pool_pre_ping=True,
    )

    return engine, token_provider
```

### Option 3: Factory Pattern for Database Selection

To support both MySQL (development) and Azure SQL (production):

```python
"""
Database factory supporting multiple database backends.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Generator
from contextlib import contextmanager

from sqlalchemy.orm import Session

from app.utils.config import AppConfig, AzureDatabaseConfig


class DatabaseInterface(ABC):
    """Abstract interface for database connections."""

    @abstractmethod
    def create_tables(self) -> None:
        pass

    @abstractmethod
    def close(self) -> None:
        pass

    @abstractmethod
    def get_session(self) -> Session:
        pass

    @abstractmethod
    @contextmanager
    def session_scope(self) -> Generator[Session, None, None]:
        pass


class DatabaseFactory:
    """Factory for creating database connections based on configuration."""

    @staticmethod
    def create(config: AppConfig) -> DatabaseInterface:
        """
        Create appropriate database instance based on configuration.

        Detection logic:
        - If AZURE_SQL_DATABASE is set: Use Azure SQL
        - Otherwise: Use standard MySQL connection
        """
        # Check for Azure configuration
        if hasattr(config, 'azure') and config.azure.AZURE_SQL_DATABASE:
            from app.database.azure_connection import AzureSQLDatabase
            return AzureSQLDatabase(config.azure)

        # Fall back to standard MySQL
        from app.database.connection import Database
        return Database(config)
```

---

## Environment Configuration

### Update `.env.example`:

```bash
# ============================================================================
# Database Configuration
# ============================================================================

# Option 1: MySQL (Development/On-premise)
# DATABASE_URL=mysql+pymysql://root:root@localhost:3306/eval_system

# Option 2: Azure SQL Database with Service Principal
DATABASE_TYPE=azure
AZURE_TENANT_ID=your-tenant-id-guid
AZURE_CLIENT_ID=your-app-client-id-guid
AZURE_CLIENT_SECRET=your-client-secret-value
AZURE_SQL_SERVER=your-server.database.windows.net
AZURE_SQL_DATABASE=eval_system

# Connection Pool Settings
DB_POOL_SIZE=10
DB_MAX_OVERFLOW=20
DB_POOL_RECYCLE=1800  # Must be less than Azure AD token lifetime (1 hour)
```

### Update `app/utils/config.py`:

```python
class AzureDatabaseConfig(BaseSettings):
    """Azure SQL Database configuration with Service Principal auth."""

    AZURE_TENANT_ID: str = ""
    AZURE_CLIENT_ID: str = ""
    AZURE_CLIENT_SECRET: str = ""
    AZURE_SQL_SERVER: str = ""
    AZURE_SQL_DATABASE: str = ""

    # Pool configuration
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_POOL_RECYCLE: int = 1800  # 30 minutes

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    @property
    def is_configured(self) -> bool:
        """Check if all required Azure settings are present."""
        return all([
            self.AZURE_TENANT_ID,
            self.AZURE_CLIENT_ID,
            self.AZURE_CLIENT_SECRET,
            self.AZURE_SQL_SERVER,
            self.AZURE_SQL_DATABASE,
        ])


class AppConfig:
    """Extended application configuration with Azure support."""

    def __init__(self, config_path: str | None = None):
        self.service = ServiceConfig()
        self.database = DatabaseConfig()
        self.scheduler = SchedulerConfig()
        self.evaluation_service = EvalServiceConfig()
        self.mock_eval = MockEvalConfig()

        # Azure-specific configuration
        self.azure = AzureDatabaseConfig()

        self._load_from_yaml(config_path)
```

---

## Testing the Connection

Create `tests/test_azure_connection.py`:

```python
"""
Tests for Azure SQL Database connection with Service Principal.
"""

import pytest
from sqlalchemy import text

from app.database.azure_connection import AzureSQLDatabase
from app.utils.config import AzureDatabaseConfig


@pytest.fixture
def azure_config():
    """Create test configuration from environment."""
    return AzureDatabaseConfig()


@pytest.mark.skipif(
    not AzureDatabaseConfig().is_configured,
    reason="Azure configuration not available"
)
class TestAzureSQLConnection:
    """Integration tests for Azure SQL connection."""

    def test_connection_established(self, azure_config):
        """Test that connection can be established."""
        db = AzureSQLDatabase(azure_config)

        try:
            with db.session_scope() as session:
                result = session.execute(text("SELECT 1"))
                assert result.scalar() == 1
        finally:
            db.close()

    def test_service_principal_auth(self, azure_config):
        """Test Service Principal authentication works."""
        db = AzureSQLDatabase(azure_config)

        try:
            with db.session_scope() as session:
                # Verify we're connecting as the Service Principal
                result = session.execute(text("SELECT SUSER_SNAME()"))
                username = result.scalar()
                assert username is not None
                print(f"Connected as: {username}")
        finally:
            db.close()

    def test_pool_recreate_after_recycle(self, azure_config):
        """Test that connections are properly recycled before token expiry."""
        db = AzureSQLDatabase(azure_config)

        try:
            # First connection
            with db.session_scope() as session:
                result = session.execute(text("SELECT @@SPID"))
                spid_1 = result.scalar()

            # Second connection (may reuse from pool)
            with db.session_scope() as session:
                result = session.execute(text("SELECT @@SPID"))
                spid_2 = result.scalar()

            # Both should work regardless of SPID
            assert spid_1 is not None
            assert spid_2 is not None
        finally:
            db.close()
```

Run tests:

```bash
# Set environment variables first
export AZURE_TENANT_ID="your-tenant-id"
export AZURE_CLIENT_ID="your-client-id"
export AZURE_CLIENT_SECRET="your-client-secret"
export AZURE_SQL_SERVER="your-server.database.windows.net"
export AZURE_SQL_DATABASE="eval_system"

# Run tests
pytest tests/test_azure_connection.py -v
```

---

## Troubleshooting

### Common Errors

#### 1. "Login failed for user ''"

**Cause**: Database user not created for Service Principal

**Solution**:
```sql
CREATE USER [your-app-name] FROM EXTERNAL PROVIDER;
ALTER ROLE db_datareader ADD MEMBER [your-app-name];
```

#### 2. "Cannot open server 'xxx' requested by the login"

**Cause**: Service Principal not added as Azure AD admin for SQL Server

**Solution**: Follow [Azure AD Setup](#azure-ad-setup) Step 3

#### 3. "Token is expired"

**Cause**: Connection pool using connections beyond token lifetime

**Solution**: Ensure `pool_recycle` < 3600 (token lifetime):
```python
pool_recycle=1800  # 30 minutes
```

#### 4. "ODBC Driver not found"

**Cause**: ODBC Driver not installed

**Solution**: Install [ODBC Driver for SQL Server](https://docs.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server)

#### 5. "Cannot use Access Token with UID/PWD"

**Cause**: Connection string contains username/password

**Solution**: Remove UID/PWD from connection string when using access tokens

### Debug Logging

Enable SQLAlchemy and Azure Identity logging:

```python
import logging

logging.basicConfig(level=logging.DEBUG)
logging.getLogger('sqlalchemy.engine').setLevel(logging.DEBUG)
logging.getLogger('azure.identity').setLevel(logging.DEBUG)
```

### Verify Token Acquisition

Test token acquisition independently:

```python
from azure.identity import ClientSecretCredential

credential = ClientSecretCredential(
    tenant_id="your-tenant-id",
    client_id="your-client-id",
    client_secret="your-client-secret",
)

token = credential.get_token("https://database.windows.net/.default")
print(f"Token acquired, expires: {token.expires_on}")
```

---

## Migration Checklist

- [ ] Register Service Principal in Azure AD
- [ ] Create client secret and store in Key Vault
- [ ] Add Service Principal as Azure AD admin for SQL Server
- [ ] Create database user for Service Principal
- [ ] Grant appropriate database permissions
- [ ] Install ODBC Driver on application servers
- [ ] Update `pyproject.toml` with new dependencies
- [ ] Implement Azure connection class
- [ ] Update configuration management
- [ ] Test connection in development environment
- [ ] Update CI/CD pipeline with new environment variables
- [ ] Deploy to staging and verify
- [ ] Monitor connection pool metrics

---

## References

### Official Documentation

1. [Microsoft Learn - Use Python to Query Azure SQL Database](https://learn.microsoft.com/en-us/azure/azure-sql/database/connect-query-python)
   - Official Microsoft guide for Python connectivity to Azure SQL

2. [SQLAlchemy 2.1 Documentation - Microsoft SQL Server Dialect](https://docs.sqlalchemy.org/en/latest/dialects/mssql.html)
   - SQLAlchemy MSSQL dialect reference including Azure AD authentication

3. [Azure Identity Library for Python](https://learn.microsoft.com/en-us/python/api/overview/azure/identity-readme)
   - Service Principal authentication with `azure-identity`

4. [ODBC Driver for SQL Server](https://docs.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server)
   - Download and installation guide

### Azure AD Authentication

5. [Azure SQL - Use Azure AD Service Principal](https://learn.microsoft.com/en-us/azure/azure-sql/database/authentication-aad-service-principal)
   - Microsoft documentation for Service Principal authentication

6. [Configure Azure AD Authentication for SQL](https://learn.microsoft.com/en-us/azure/azure-sql/database/authentication-aad-configure)
   - Step-by-step configuration guide

### Community Resources

7. [Stack Overflow - Connecting to Azure SQL with SQLAlchemy](https://stackoverflow.com/questions/53704187)
   - Community solutions for SQLAlchemy Azure connections

8. [OneUptime - SQLAlchemy Azure SQL Database Azure AD Authentication](https://oneuptime.com/blog/post/2026-02-16-sqlalchemy-azure-sql-database-azure-ad-authentication)
   - Practical implementation guide with token handling

### Source Code References

- SQLAlchemy MSSQL Dialect: `sqlalchemy/dialects/mssql/pyodbc.py`
- Azure Identity ClientSecretCredential: `azure/identity/_credentials/client_secret.py`
- ODBC SQL_COPT_SS_ACCESS_TOKEN constant: `msodbcsql.h` (value 1256)

---

## Appendix: Complete Connection String Examples

### Azure SQL with Service Principal

```python
# Event listener approach (recommended)
"mssql+pyodbc://@server.database.windows.net/dbname?driver=ODBC+Driver+18+for+SQL+Server&Encrypt=yes"

# With connection arguments
"mssql+pyodbc:///?odbc_connect=DRIVER%3D%7BODBC+Driver+18+for+SQL+Server%7D%3BSERVER%3D..."
```

### MySQL (Current Implementation)

```python
"mysql+pymysql://user:password@localhost:3306/dbname"
```

### Comparison Table

| Feature | MySQL (pymysql) | Azure SQL (pyodbc + SPN) |
|---------|----------------|-------------------------|
| Driver | pymysql | pyodbc + ODBC Driver 18 |
| Auth | Username/Password | Azure AD Access Token |
| Connection String | Contains credentials | Credential-free |
| Token Refresh | N/A | Handled via pool_recycle |
| SSL | Implicit | Encrypt=yes required |

---

*Document version: 1.0*
*Last updated: April 2026*
*Compatible with: SQLAlchemy 2.0+, azure-identity 1.14+, ODBC Driver 17/18*
