from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from app.config import artifacts_dir, source_dir
from app.db import init_db
from app.web.routes import router as web_router
from app.web.templates_engine import templates

app = FastAPI(title="TC Fest Face Search POC")

app.mount("/static", StaticFiles(directory="app/web/static"), name="static")
app.mount("/artifacts", StaticFiles(directory=str(artifacts_dir)), name="artifacts")
app.mount("/tcf", StaticFiles(directory=str(source_dir)), name="tcf")
app.include_router(web_router)


@app.on_event("startup")
def startup_event():
    init_db()


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "tcf-face-search-poc"}
