from __future__ import annotations

import os


SQLALCHEMY_DATABASE_URI = "postgresql+psycopg2://superset:superset@superset-db:5432/superset"
SECRET_KEY = os.getenv("SUPERSET_SECRET_KEY", "early-warning-demo-secret-key")
WTF_CSRF_ENABLED = True
TALISMAN_ENABLED = False
ROW_LIMIT = 5000
SQLLAB_CTAS_NO_LIMIT = True

FEATURE_FLAGS = {
    "ENABLE_TEMPLATE_PROCESSING": True,
}

PREVENT_UNSAFE_DB_CONNECTIONS = False
