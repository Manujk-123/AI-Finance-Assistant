import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import models  # noqa: F401  (registers tables)
from app.db import Base, engine
from app.routers import api
from app.services import categorizer

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)  # fine for a single-user app; Alembic migrations are the next step up
    categorizer.get_model()  # load (or train) once at startup, not on the first request
    yield


app = FastAPI(title="AI Finance Assistant", description="Paste bank SMS, get categorized spending and a forecast.", lifespan=lifespan)
app.include_router(api.router)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")
