import os
import tempfile

# Must be set BEFORE the app is imported (settings are read at import time).
_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["ARTIFACTS_DIR"] = f"{_tmp}/artifacts"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:  # runs startup, which trains the categorizer once
        yield c


@pytest.fixture
def db():
    with SessionLocal() as s:
        yield s


SWIGGY = "Rs.649.00 debited from A/c XX4821 on 18-11-2026 to VPA swiggy@icici (UPI Ref 4012345678). -HDFC Bank"
SALARY = "Rs 62000 credited to your a/c XX4821 on 01/11/2026 - SALARY ACME TECH. Avl bal Rs 91,204.50"
