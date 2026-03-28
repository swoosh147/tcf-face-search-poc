from pathlib import Path
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_title: str = "TC Fest Face Search POC"
    data_dir: Path = Path("./data")
    artifacts_dir: Path = Path("./artifacts")
    uploads_dir: Path = Path("./uploads/query")
    source_dir: Path = Path("./tcf")
    similarity_threshold: float = 0.74
    max_upload_mb: int = 10
    model_provider: str = "CPUExecutionProvider"
    report_page_size: str = "A4"

    class Config:
        env_file = ".env"


settings = Settings()

data_dir = settings.data_dir
artifacts_dir = settings.artifacts_dir
uploads_dir = settings.uploads_dir
source_dir = settings.source_dir
similarity_threshold = settings.similarity_threshold

data_dir.mkdir(parents=True, exist_ok=True)
artifacts_dir.mkdir(parents=True, exist_ok=True)
uploads_dir.mkdir(parents=True, exist_ok=True)

for subdir in ["crops", "previews", "persons", "reports"]:
    (artifacts_dir / subdir).mkdir(parents=True, exist_ok=True)
