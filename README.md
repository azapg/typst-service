# Typst Service MVP

A small FastAPI microservice for storing Typst templates and compiling them with runtime data.

It includes:

- A JSON API for template creation and compilation.
- A lightweight browser frontend for interactive testing.
- Docker packaging with Typst binary and custom fonts support.

## What it is

This project is an MVP rendering service for Typst documents.  
You create templates once, then repeatedly compile them with different payloads and assets.

Core runtime behavior:

- Templates are stored in SQLite.
- Each compile request uses an isolated temporary workspace.
- Asset URLs are downloaded into that workspace.
- Typst is executed with `--root <workspace>` to sandbox file access.
- A hard `timeout=5` protects against runaway template execution.

## Architecture

- **Backend:** Python + FastAPI (`app/main.py`)
- **Storage:** SQLite (`templates.db` by default)
- **Compiler:** Typst CLI (`typst compile ...`)
- **Workspace:** `/dev/shm` when available (or system temp fallback)
- **Auth:** `Authorization: Bearer <TOKEN>` on API routes
- **Frontend tester:** Static page served at `/` (`app/static/index.html`)

## Project layout

```text
app/
  auth.py
  config.py
  database.py
  main.py
  models.py
  static/index.html
fonts/
Dockerfile
requirements.txt
spec.md
```

## API summary

### `POST /templates`

Creates and stores a new template.

Request:

```json
{
  "name": "Invoice Variant A",
  "typst_code": "#let payload = json.decode(sys.inputs.at(\"payload\")) ..."
}
```

Response:

```json
{
  "template_id": "tpl_ab12cd34"
}
```

### `POST /compile`

Compiles a stored template using data and optional assets.

Request:

```json
{
  "template_id": "tpl_ab12cd34",
  "format": "svg",
  "data": {
    "invoice_id": "COT-001",
    "company_name": "Acme"
  },
  "assets": {
    "logo": "https://example.com/logo.png"
  }
}
```

Response is raw file bytes with content type based on format:

- `svg` → `image/svg+xml`
- `png` → `image/png`
- `pdf` → `application/pdf`

## Authentication

All API endpoints require a bearer token.

- Header: `Authorization: Bearer <TOKEN>`
- Env var: `API_TOKEN`
- Default token if unset: `local-dev-token`

## Run locally (without Docker)

1. Create a virtual environment and install dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

2. Set environment variables:

```powershell
$env:API_TOKEN = "change-me"
$env:DB_PATH = "templates.db"
```

3. Start the service:

```powershell
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

4. Open the test UI:

`http://localhost:8000`

## Run with Docker

Build:

```powershell
docker build -t typst-service .
```

Run:

```powershell
docker run --rm -p 8000:8000 -e API_TOKEN=change-me typst-service
```

Then open `http://localhost:8000`.

## Deploy on Railway (easy path)

This repository is Railway-ready using `Dockerfile` + `railway.json`.

1. Push this repo to GitHub.
2. In Railway, click **New Project** → **Deploy from GitHub repo**.
3. Select this repository.
4. Set environment variables:
   - `API_TOKEN` = a strong secret token
   - `DB_PATH` = `/data/templates.db` (recommended with a mounted volume)
5. Add a Railway Volume mounted at `/data` if you want SQLite persistence across redeploys.
6. Deploy.

Railway will provide a public URL.  
Health endpoint: `/healthz`

### Railway notes

- The container listens on `PORT` automatically (`${PORT:-8000}` fallback).
- Without a mounted volume, SQLite data is ephemeral.
- Keep `API_TOKEN` secret and use HTTPS endpoints only.

## Frontend tester usage

The page at `/` has two views:

1. **Template Manager**: list/create/update/delete templates and pick one for Playground.
2. **Playground**: left-side settings + payload editor, right-side live render preview.

Quick flow:

1. Enter bearer token.
2. Create or select a template in **Template Manager**.
3. Switch to **Playground** and tweak data/assets.
4. Choose payload mode:
   - **Key/value editor** for simple field edits.
   - **Raw JSON** for full custom nested payloads.
5. Keep **Auto-render** enabled to measure real-time response (`Rendered in X ms`).
6. Download the latest output with **Download**.

## cURL examples

Create template:

```powershell
curl -X POST "http://localhost:8000/templates" `
  -H "Authorization: Bearer change-me" `
  -H "Content-Type: application/json" `
  -d "{\"name\":\"Invoice Variant A\",\"typst_code\":\"#let payload = json.decode(sys.inputs.at(\\\"payload\\\"))\\nInvoice: #payload.invoice_id\"}"
```

Compile template:

```powershell
curl -X POST "http://localhost:8000/compile" `
  -H "Authorization: Bearer change-me" `
  -H "Content-Type: application/json" `
  -d "{\"template_id\":\"tpl_ab12cd34\",\"format\":\"svg\",\"data\":{\"invoice_id\":\"COT-001\"},\"assets\":{}}" `
  --output output.svg
```

## How payloads are passed to Typst

During compilation, the service builds a consolidated JSON object:

```json
{
  "...data_fields": "...",
  "resolved_assets": {
    "logo": "logo.png"
  }
}
```

This object is serialized and sent via:

```text
--input payload='<json>'
```

In Typst, read it with:

```typst
#let payload = json.decode(sys.inputs.at("payload"))
```

## Notes

- Ensure your template expects the payload shape your client sends.
- Asset URLs must be publicly reachable by the service runtime.
- Place custom font files under `fonts/` so Docker image installs them.

## License

Licensed under the MIT License. See `LICENSE`.
