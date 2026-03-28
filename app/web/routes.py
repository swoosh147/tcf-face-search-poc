from fastapi import APIRouter, UploadFile, File, Form, Request, HTTPException
from fastapi.responses import HTMLResponse, FileResponse
from starlette.background import BackgroundTask
from pathlib import Path
from typing import Optional, List
from datetime import datetime
import tempfile
import zipfile
import re

from app.services.search import FaceSearcher
from app.services.reporting import ReportGenerator
from app.db import SessionLocal, Person
from app.config import similarity_threshold, artifacts_dir
from app.web.templates_engine import templates

router = APIRouter()

_search_cache = {"results": None, "timestamp": None}
_unsafe_filename_pattern = re.compile(r'[<>:"/\\|?*]')


def _parse_optional_int(value: Optional[str]) -> Optional[int]:
    if value is None:
        return None

    normalized = value.strip()
    if not normalized:
        return None

    return int(normalized)


def _sanitize_download_name(name: str) -> str:
    sanitized = _unsafe_filename_pattern.sub("", name).strip()
    return sanitized or "download"


def _build_zip_archive(prefix: str, files: List[tuple[Path, str]]) -> Path:
    safe_prefix = _sanitize_download_name(prefix)
    with tempfile.NamedTemporaryFile(
        delete=False,
        suffix=".zip",
        prefix=f"{safe_prefix}_",
    ) as tmp_file:
        archive_path = Path(tmp_file.name)

    with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for source_path, archive_name in files:
            archive.write(source_path, archive_name)

    return archive_path


def _cleanup_temp_file(file_path: Path) -> None:
    try:
        file_path.unlink(missing_ok=True)
    except OSError:
        pass


@router.get("/", response_class=HTMLResponse)
async def person_list(
    request: Request,
    min_age: Optional[str] = None,
    max_age: Optional[str] = None,
    glasses: Optional[str] = None,
    beard: Optional[str] = None,
):
    db = SessionLocal()
    try:
        query = db.query(Person).filter(Person.face_count > 0)

        min_age_value = _parse_optional_int(min_age)
        max_age_value = _parse_optional_int(max_age)

        if min_age_value is not None:
            query = query.filter(Person.age_estimate >= min_age_value)
        if max_age_value is not None:
            query = query.filter(Person.age_estimate <= max_age_value)
        if glasses is not None and glasses:
            query = query.filter(Person.glasses_estimate == glasses)
        if beard is not None and beard:
            query = query.filter(Person.beard_estimate == beard)

        persons = query.order_by(Person.id).all()

        return templates.TemplateResponse(
            request,
            "person_list.html",
            {
                "persons": persons,
                "glasses": glasses,
                "beard": beard,
            },
        )
    finally:
        db.close()


@router.get("/persons/{person_code}", response_class=HTMLResponse)
async def person_detail(request: Request, person_code: str):
    db = SessionLocal()
    try:
        person = db.query(Person).filter(Person.person_code == person_code).first()
        if not person:
            raise HTTPException(status_code=404, detail="Person not found")
        return templates.TemplateResponse(
            request, "person_detail.html", {"person": person}
        )
    finally:
        db.close()


@router.get("/search", response_class=HTMLResponse)
async def search_form(request: Request):
    return templates.TemplateResponse(
        request,
        "search_form.html",
        {"default_threshold": similarity_threshold},
    )


@router.post("/search", response_class=HTMLResponse)
async def search_results(
    request: Request,
    file: UploadFile = File(...),
    threshold: Optional[float] = Form(None),
):
    if file.size > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File too large (max 10MB)")

    file_bytes = await file.read()

    searcher = FaceSearcher()
    try:
        result = searcher.search(file_bytes, threshold)

        global _search_cache
        _search_cache["results"] = result
        _search_cache["timestamp"] = result
        _search_cache["filters"] = {"threshold": threshold}

        return templates.TemplateResponse(
            request, "search_results.html", {"result": result}
        )
    finally:
        searcher.cleanup()


@router.get("/downloads/person/{person_code}")
async def download_person(person_code: str):
    db = SessionLocal()
    try:
        person = db.query(Person).filter(Person.person_code == person_code).first()
        if not person:
            raise HTTPException(status_code=404, detail="Person not found")

        person_dir = artifacts_dir / "persons" / person_code
        if not person_dir.exists():
            raise HTTPException(status_code=404, detail="Person directory not found")

        files_to_archive: List[tuple[Path, str]] = []
        for file_path in person_dir.rglob("*"):
            if file_path.is_file():
                files_to_archive.append(
                    (file_path, str(file_path.relative_to(person_dir)))
                )

        safe_name = _sanitize_download_name(person_code)
        zip_path = _build_zip_archive(safe_name, files_to_archive)

        return FileResponse(
            path=zip_path,
            media_type="application/zip",
            filename=f"{safe_name}.zip",
            background=BackgroundTask(_cleanup_temp_file, zip_path),
        )
    finally:
        db.close()


@router.get("/reports/person/{person_code}")
async def generate_person_report(person_code: str):
    db = SessionLocal()
    try:
        person = db.query(Person).filter(Person.person_code == person_code).first()
        if not person:
            raise HTTPException(status_code=404, detail="Person not found")

        generator = ReportGenerator()
        report_path = generator.generate_person_report(person)
        safe_name = _sanitize_download_name(person_code)

        return FileResponse(
            report_path,
            media_type="application/pdf",
            filename=f"{safe_name}_report.pdf",
        )
    finally:
        db.close()


@router.get("/downloads/search-results")
async def download_search_results():
    global _search_cache
    result = _search_cache.get("results")

    if not result or not result.get("success"):
        raise HTTPException(status_code=404, detail="No search results available")

    matched_persons = result.get("results", [])

    if not matched_persons:
        raise HTTPException(
            status_code=404, detail="No matched persons in search results"
        )

    files_to_archive: List[tuple[Path, str]] = []
    for person_data in matched_persons:
        person_code = person_data["person_code"]
        person_dir = artifacts_dir / "persons" / person_code

        if person_dir.exists():
            safe_person_code = _sanitize_download_name(person_code)
            for file_path in person_dir.rglob("*"):
                if file_path.is_file():
                    relative_name = file_path.relative_to(person_dir)
                    archive_name = f"{safe_person_code}/{relative_name}"
                    files_to_archive.append((file_path, str(archive_name)))

    zip_path = _build_zip_archive("search_results", files_to_archive)

    return FileResponse(
        path=zip_path,
        media_type="application/zip",
        filename="search_results.zip",
        background=BackgroundTask(_cleanup_temp_file, zip_path),
    )


@router.get("/reports/search-results")
async def generate_search_results_report():
    global _search_cache
    result = _search_cache.get("results")

    if not result or not result.get("success"):
        raise HTTPException(status_code=404, detail="No search results available")

    filters = _search_cache.get("filters", {})

    generator = ReportGenerator()
    report_path = generator.generate_search_results_report(result, filters)

    report_filename = _sanitize_download_name(report_path.name)

    return FileResponse(
        report_path,
        media_type="application/pdf",
        filename=report_filename,
    )


@router.get("/reports/person-list")
async def generate_person_list_report(
    min_age: Optional[int] = None,
    max_age: Optional[int] = None,
    gender: Optional[str] = None,
    glasses: Optional[str] = None,
    beard: Optional[str] = None,
):
    db = SessionLocal()
    try:
        query = db.query(Person).filter(Person.face_count > 0)

        if min_age is not None:
            query = query.filter(Person.age_estimate >= min_age)
        if max_age is not None:
            query = query.filter(Person.age_estimate <= max_age)
        if gender is not None and gender:
            query = query.filter(Person.gender_estimate == gender)
        if glasses is not None and glasses:
            query = query.filter(Person.glasses_estimate == glasses)
        if beard is not None and beard:
            query = query.filter(Person.beard_estimate == beard)

        persons = query.order_by(Person.id).all()

        generator = ReportGenerator()
        report_path = generator.generate_person_list_report(
            persons,
            {
                "min_age": min_age,
                "max_age": max_age,
                "gender": gender,
                "glasses": glasses,
                "beard": beard,
            },
        )

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = _sanitize_download_name(f"person_list_report_{timestamp}.pdf")
        return FileResponse(
            report_path,
            media_type="application/pdf",
            filename=filename,
        )
    finally:
        db.close()
