from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth
from app.core.config import settings

app = FastAPI(title="CampusCare API", openapi_url=None if settings.app_env == "production" else "/openapi.json")
app.add_middleware(CORSMiddleware, allow_origins=settings.origins, allow_methods=["*"],
                   allow_headers=["Authorization", "Content-Type"])
app.include_router(auth.router)


@app.get("/health")
def health():
    return {"status": "ok"}
