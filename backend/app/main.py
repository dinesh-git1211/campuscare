from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, complaints, departments, staff
from app.core.config import settings
from app.ml import classifier

@asynccontextmanager
async def lifespan(_: FastAPI):
    classifier.load_model()  # load once at startup, so the first report is not timed out while the model loads
    yield


app = FastAPI(title="CampusCare API", lifespan=lifespan,
              openapi_url=None if settings.app_env == "production" else "/openapi.json")
app.add_middleware(CORSMiddleware, allow_origins=settings.origins, allow_methods=["*"],
                   allow_headers=["Authorization", "Content-Type"])
app.include_router(auth.router)
app.include_router(complaints.router)
app.include_router(departments.router)
app.include_router(staff.router)


@app.get("/health")
def health():
    return {"status": "ok"}
