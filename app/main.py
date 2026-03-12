from __future__ import annotations

from pathlib import Path
import json
import secrets
import subprocess
import tempfile
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import urlretrieve

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from .auth import require_bearer_token
from .config import ALLOWED_FORMATS, WORKSPACE_BASE
from .database import (
    delete_template,
    get_template,
    get_template_code,
    init_db,
    insert_template,
    list_templates,
    update_template,
)
from .models import (
    CompileRequest,
    CreateTemplateRequest,
    CreateTemplateResponse,
    TemplateDetail,
    TemplateSummary,
    UpdateTemplateRequest,
)

app = FastAPI(title="Typst Service MVP")
STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

MIME_BY_FORMAT = {
    "pdf": "application/pdf",
    "svg": "image/svg+xml",
    "png": "image/png",
}


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/healthz", include_in_schema=False)
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.post(
    "/templates",
    dependencies=[Depends(require_bearer_token)],
    response_model=CreateTemplateResponse,
)
def create_template(payload: CreateTemplateRequest) -> CreateTemplateResponse:
    template_id = f"tpl_{secrets.token_hex(8)}"
    insert_template(template_id=template_id, name=payload.name, typst_code=payload.typst_code)
    return CreateTemplateResponse(template_id=template_id)


@app.get(
    "/templates",
    dependencies=[Depends(require_bearer_token)],
    response_model=list[TemplateSummary],
)
def get_templates() -> list[TemplateSummary]:
    return [TemplateSummary(**record) for record in list_templates()]


@app.get(
    "/templates/{template_id}",
    dependencies=[Depends(require_bearer_token)],
    response_model=TemplateDetail,
)
def get_template_by_id(template_id: str) -> TemplateDetail:
    record = get_template(template_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown template_id")
    return TemplateDetail(**record)


@app.put(
    "/templates/{template_id}",
    dependencies=[Depends(require_bearer_token)],
    response_model=TemplateDetail,
)
def put_template(template_id: str, payload: UpdateTemplateRequest) -> TemplateDetail:
    updated = update_template(template_id=template_id, name=payload.name, typst_code=payload.typst_code)
    if updated is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown template_id")
    return TemplateDetail(**updated)


@app.delete("/templates/{template_id}", dependencies=[Depends(require_bearer_token)], status_code=204)
def remove_template(template_id: str) -> Response:
    deleted = delete_template(template_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown template_id")
    return Response(status_code=204)


def _download_assets(workspace: Path, assets: dict[str, str]) -> dict[str, str]:
    resolved_assets: dict[str, str] = {}
    for key, asset_url in assets.items():
        parsed = urlparse(asset_url)
        suffix = Path(parsed.path).suffix or ".bin"
        safe_key = "".join(char if char.isalnum() or char in {"_", "-"} else "_" for char in key)
        local_name = f"{safe_key}{suffix}"
        output_path = workspace / local_name
        urlretrieve(asset_url, output_path)  # noqa: S310
        resolved_assets[key] = local_name
    return resolved_assets


@app.post("/compile", dependencies=[Depends(require_bearer_token)])
def compile_template(payload: CompileRequest) -> Response:
    if payload.format not in ALLOWED_FORMATS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported format '{payload.format}'",
        )

    typst_code = get_template_code(payload.template_id)
    if typst_code is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown template_id")

    workspace_root = WORKSPACE_BASE if WORKSPACE_BASE.exists() else Path(tempfile.gettempdir())
    with tempfile.TemporaryDirectory(dir=workspace_root) as workspace_dir:
        workspace = Path(workspace_dir)
        main_typ = workspace / "main.typ"
        main_typ.write_text(typst_code, encoding="utf-8")

        try:
            resolved_assets = _download_assets(workspace, {k: str(v) for k, v in payload.assets.items()})
        except (HTTPError, URLError, OSError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Failed to fetch assets: {exc}",
            ) from exc

        compile_payload_dict = dict(payload.data)
        compile_payload_dict["resolved_assets"] = resolved_assets
        compile_payload = json.dumps(compile_payload_dict, separators=(",", ":"))

        output_file = workspace / f"output.{payload.format}"
        command = [
            "typst",
            "compile",
            "--root",
            str(workspace),
            "--input",
            f"payload={compile_payload}",
            str(main_typ),
            str(output_file),
        ]

        try:
            subprocess.run(
                command,
                check=True,
                capture_output=True,
                text=True,
                timeout=5,
            )
        except subprocess.TimeoutExpired as exc:
            raise HTTPException(
                status_code=status.HTTP_408_REQUEST_TIMEOUT,
                detail="Compilation timed out",
            ) from exc
        except subprocess.CalledProcessError as exc:
            detail = exc.stderr.strip() if exc.stderr else "Compilation failed"
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=detail,
            ) from exc
        except FileNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="typst binary not found",
            ) from exc

        if not output_file.exists():
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Compilation succeeded but output file is missing",
            )

        body = output_file.read_bytes()

    return Response(content=body, media_type=MIME_BY_FORMAT[payload.format])

