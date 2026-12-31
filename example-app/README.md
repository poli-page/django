# `django-poli-page` example project

Minimal Django 5 project demonstrating the Poli Page Python SDK through `django-poli-page`, with one route for each demo call. The numbered steps started as the demo contract in [poli-page/django#2](https://github.com/poli-page/django/issues/2); the SDK's [Methods](https://github.com/poli-page/sdk-python#methods) reference lists every method.

## Setup

```bash
cd example-app
uv sync
# Export your key (real shell env wins over the .env template):
export POLI_PAGE_API_KEY=pp_sandbox_your_key
# Optional: point at another API host
# export POLI_PAGE_BASE_URL=https://api.example.com
uv run python manage.py runserver
```

Then open <http://localhost:8000/> — the Poli Page demo explorer: pick a call, edit its fields, run it and see the handler's code and the result. The page is the vendored `demo/static/poli-demo/` kit (not edited here) and reads `GET /demo-manifest.json` (`demo/static/demo-manifest.json`), whose `code` for each call is the handler's own source, checked by `tests/test_demo.py`. `POST /documents` and the thumbnails, proof, verify and `/me` routes answer the SDK's result with the API's camelCase names; thumbnails come as an array. `POST /documents` also answers the document id as `id`, the key the page reads to unlock the stored-document calls.

Known limit: the page runs each call with `fetch`, and `GET /documents/<id>` answers a `302` to the presigned storage URL, which a cross-origin `fetch` cannot read when the storage sends no CORS headers; the page may then show that call as failed. `curl -L` or opening the URL in the browser follows the redirect.

## Routes

| Demo step | URL | View |
|---|---|---|
| (UI) | `GET /` | `dashboard` |
| (UI) | `GET /demo-manifest.json` | `demo_manifest` |
| (UI) | `GET /poli-demo/<path>` | `django.views.static.serve` (the kit's files) |
| 1. `render.pdf` | `GET /render/pdf` | `render_pdf` |
| 2. `render.pdf_stream` | `GET /render/stream` | `render_stream` |
| 2b. `render.preview` | `GET /render/preview` | `render_preview` |
| 3. `render_to_file` | `POST /render/file` | `render_to_file` |
| 4. `render.document` | `POST /documents` | `document_create` |
| 5. `documents.get` | `GET /documents/<id>` | `document_handle` |
| 6. `documents.thumbnails` | `GET /documents/<id>/thumbnails` | `document_thumbnails` |
| 7. `documents.preview` | `GET /documents/<id>/preview` | `document_preview` |
| 8. `documents.delete` | `DELETE /documents/<id>` | `document_handle` |
| 8b. `documents.proof` | `GET /documents/<id>/proof` | `document_proof` |
| 8c. `documents.get`, then `documents.verify` | `GET /documents/<id>/verify` | `document_verify` |
| 8d. `auth.whoami` | `GET /me` | `whoami` |
| 9. Error handling | `GET /errors/not-found` | `error_not_found` |

The five render routes (`/render/pdf`, `/render/stream`, `/render/preview`, `/render/file`, `/documents`) read the optional query parameters `project`, `template` and `name`, defaulting to `getting-started`, `welcome` and `SDK Demo`; the SDK input is `{ project, template, data: { name } }`. `GET /documents/<id>/thumbnails` reads the optional `shortSide` (the short side of each page in pixels, an integer, whose bounds the API checks) and `format` (`png`, `jpeg`, `webp`) and sends only the ones set, so the API applies its own defaults; any other value answers `400` with `{"code": "VALIDATION_ERROR", "message": …, "status": 400, "requestId": null}`, without calling the API. Without parameters, every render uses the `getting-started` project's `welcome` template, provisioned into the `sandbox` environment of every organization. The key's environment selects the published copy, so no input carries a version. `GET /documents/<id>` answers a `302` redirect to the document's presigned PDF URL. `GET /errors/not-found` renders the template `does-not-exist` with data `{}` and does not catch the error: django-poli-page's error handler, on by default, answers `404` with the error's `to_payload()` body, `{"code": "TEMPLATE_NOT_FOUND", "message": …, "status": 404, "requestId": …}`.

## Snippets

`snippets/` holds the code the documentation site shows and the repository's README links to, one file per snippet. These files are not routes of this app: `tests/test_snippets.py` runs them, and compares the declarations of `snippets/api/` (the API page) with the package's signatures. `snippets/test_quick_start_views.py` (the Testing page) is itself a test, which `uv run pytest` collects.

## Contract tests

`tests/test_contract.py` runs the integration cases of the [Poli Page API contract](https://github.com/poli-page/api-contract) against this app, with its SDK pointed at a local mock server. It also checks that the explorer's manifest makes exactly the contract's demo calls, plus `render_to_file` and the error one, with the contract repo's `check-consumer.py`, which it downloads with `curl` at the commit `api-contract.pin` names. Its `docs` command also fails the run when the repository's README or the documentation site does not name a demo route; in a shallow clone, the test clones the repository from GitHub to read the release tags:

```bash
uv sync
POLI_CONTRACT=<path to contract.json> uv run pytest
```

## Smoke-test via the management command

```bash
uv run python manage.py poli_page_render \
    --project=getting-started \
    --template=welcome \
    --data='{"name":"CLI"}' \
    --output=./welcome.pdf
```

If the file at `./welcome.pdf` opens to a styled welcome page, the integration works end-to-end.
