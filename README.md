# django-poli-page

[![Pypi](https://img.shields.io/pypi/v/django-poli-page?style=flat&logo=python&logoColor=ffffff&label=Pypi&cacheSeconds=3600)](https://pypi.org/project/django-poli-page/)
[![Downloads](https://img.shields.io/pypi/dm/django-poli-page?style=flat&logo=python&logoColor=ffffff&label=Downloads&cacheSeconds=3600)](https://pypi.org/project/django-poli-page/)
[![Ci](https://img.shields.io/github/actions/workflow/status/poli-page/django/ci.yml?branch=main&style=flat&logo=githubactions&logoColor=ffffff&label=Ci)](https://github.com/poli-page/django/actions/workflows/ci.yml)
[![Codeql](https://img.shields.io/github/actions/workflow/status/poli-page/django/codeql.yml?branch=main&style=flat&logo=github&logoColor=ffffff&label=Codeql)](https://github.com/poli-page/django/actions/workflows/codeql.yml)
[![Coverage](https://img.shields.io/codecov/c/github/poli-page/django?style=flat&logo=codecov&logoColor=ffffff&label=Coverage)](https://codecov.io/gh/poli-page/django)
[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12%20%7C%203.13-blue?style=flat&logo=python&logoColor=ffffff)](https://github.com/poli-page/django)
[![Django](https://img.shields.io/badge/Django-4.2%20%7C%205.0%20%7C%205.1%20%7C%205.2%20%7C%206.0-blue?style=flat&logo=django&logoColor=ffffff)](https://www.djangoproject.com/)
[![Types](https://img.shields.io/badge/Types-py.typed-blue?style=flat&logo=python&logoColor=ffffff)](https://peps.python.org/pep-0561/)
[![Linter](https://img.shields.io/badge/Linter-Ruff-blue?style=flat&logo=python&logoColor=ffffff)](https://github.com/astral-sh/ruff)
[![Deps](https://img.shields.io/badge/Deps-up%20to%20date-brightgreen?style=flat&logo=python&logoColor=ffffff)](https://github.com/poli-page/django/network/dependencies)
[![Docs](https://img.shields.io/badge/Docs-online-brightgreen?style=flat&logo=readthedocs&logoColor=ffffff)](https://poli-page.github.io/django/getting-started/install/)
[![License](https://img.shields.io/github/license/poli-page/django?style=flat&logo=gnu&logoColor=ffffff&label=License)](LICENSE)

> Render Poli Page documents as Django HTTP responses.

→ **Documentation**: https://poli-page.github.io/django/

## About

`django-poli-page` is a reusable Django app around the official `poli-page` Python SDK. You add it to `INSTALLED_APPS`, declare a `POLI_PAGE` settings dict, and you return PDFs, streamed PDFs, stored-document HTML previews, and presigned-URL redirects from your views with one helper call each. The app validates configuration at startup, exposes a lazy `PoliPage` singleton, and bridges the SDK's retry and error hooks onto Django signals.

**When to use this:**
- You render invoices, contracts, statements or reports from Django views and want the right `Content-Disposition`, `Cache-Control` and `Content-Type` without rewriting them on each route.
- You want SDK retries and terminal errors observable through `django.dispatch` instead of bespoke callbacks.
- You want `manage.py` to fail loudly when your `POLI_PAGE` settings are wrong.

**When not to:**
- You need a templatetag library, a class-based view mixin, or a database model for documents — this app deliberately does not ship those.

## Requirements

- Python 3.11+
- Django 4.2 LTS, 5.0, 5.1, 5.2 LTS, or 6.0
- The `poli-page` Python SDK 0.17.x (installed with the app, `poli-page>=0.17,<0.18`; the unreleased `main` already requires 0.29, see the [Changelog](CHANGELOG.md))
- A Poli Page API key (`pp_{environment}_…`, see [API keys](#api-keys))

## Install

```bash
pip install django-poli-page
```

This installs the `poli-page` SDK 0.17.x with it.

Add the app to `INSTALLED_APPS` and declare the `POLI_PAGE` dict in `settings.py`, as [`install_settings.py`](https://github.com/poli-page/django/blob/main/example-app/snippets/install_settings.py) shows. Then export your key:

```bash
export POLI_PAGE_API_KEY=pp_sandbox_your_key_here
```

You get a key from the dashboard at [app.poli.page](https://app.poli.page) under **Settings → API Keys**. Smoke-test the wiring from the command line:

```bash
python manage.py poli_page_render \
    --project=getting-started \
    --template=welcome \
    --data='{"name":"World"}' \
    --output=welcome.pdf
```

### API keys

A key belongs to one environment of your organization and reads `pp_{environment}_{32 hex characters}`. The environment selects which published copy of a project a render uses, so a render input names a project and a template, never a version.

| Environment                           | Key            | Watermark | Counted |
| ------------------------------------- | -------------- | --------- | ------- |
| `sandbox` (every org)                 | `pp_sandbox_…` | yes       | no      |
| `live` (every org, deletable on Pro+) | `pp_live_…`    | no        | yes     |
| created on Pro+ (e.g. `staging`)      | `pp_staging_…` | no        | yes     |

"Counted" means the render counts toward the organization's monthly PDF quota.

## Quick start

A view that renders a template and answers the PDF: [`quick_start_views.py`](https://github.com/poli-page/django/blob/main/example-app/snippets/quick_start_views.py).

## Configuration

You configure everything through a single `POLI_PAGE` dict in your settings module. `AppConfig.ready()` validates the dict at startup and surfaces problems through `manage.py check`.

| Key | Default | Description |
|---|---|---|
| `API_KEY` | `POLI_PAGE_API_KEY` env var | Your Poli Page key, a non-empty string. A key that does not match `pp_{environment}_{32 lowercase hex characters}` raises one startup warning, which shows no part of the key, and the app starts anyway: the API decides whether the key is valid. When `API_KEY` is absent, the same check applies to the `POLI_PAGE_API_KEY` env var. |
| `BASE_URL` | SDK default | Override the API host. |
| `TIMEOUT` | SDK default | Per-request timeout in seconds (0 < value <= 600). |
| `RETRIES.MAX_RETRIES` | SDK default | Retries after the first attempt (0-10), so a call makes at most `MAX_RETRIES + 1` attempts. `MAX_ATTEMPTS` is the deprecated former name, same meaning. |
| `RETRIES.DELAY_SECONDS` | SDK default | Base delay between retry attempts (0-30). |
| `ON_RETRY` | signal dispatch | Dotted path to a callable `(RetryEvent) -> None`. |
| `ON_ERROR` | signal dispatch | Dotted path to a callable `(PoliPageError) -> None`. |
| `HTTP_CLIENT` | SDK default | Dotted path to a factory returning an `httpx.Client`. |
| `ERROR_HANDLER` | `True` | Install the error handler middleware (see [Errors](#errors)). `False` leaves `MIDDLEWARE` untouched. |

For a timeout and retries, see [`configuration_settings.py`](https://github.com/poli-page/django/blob/main/example-app/snippets/configuration_settings.py).

When `ON_RETRY` or `ON_ERROR` is unset, the SDK hooks dispatch through Django signals instead (see API at a glance).

## API at a glance

| Symbol | Purpose |
|---|---|
| `django_poli_page.client` | Lazy `PoliPage` singleton, built on first attribute access. |
| `django_poli_page.http.pdf_response` | Wrap PDF bytes in an `HttpResponse` with PDF headers and disposition. |
| `django_poli_page.http.pdf_stream_response` | Stream a PDF in a `StreamingHttpResponse`. Pass the SDK stream as is, `pdf_stream_response(client.render.pdf_stream(input))`: the render and the download start in the view, so an SDK error reaches the error handler instead of a 200 PDF that has already started. |
| `django_poli_page.http.preview_response` | Return a preview's HTML as `text/html`: `client.render.preview(input)`, or `client.documents.preview(id)` for a stored document. |
| `django_poli_page.http.document_redirect_response` | Redirect (302 or 301) to a document's presigned PDF URL. |
| `django_poli_page.middleware.PoliPageErrorMiddleware` | Error handler, on by default: answers a `PoliPageError` as JSON. |
| `django_poli_page.signals.poli_page_retry` | Sent before each SDK retry sleep with the `RetryEvent`. |
| `django_poli_page.signals.poli_page_error` | Sent on terminal SDK failure with the `PoliPageError`. |
| `manage.py poli_page_render` | Render a template end-to-end from the CLI; exits non-zero on `PoliPageError`. |

## Errors

### Error handler (on by default)

When the app starts, it appends `django_poli_page.middleware.PoliPageErrorMiddleware` to `MIDDLEWARE`. A `PoliPageError` that a view does not catch is answered as JSON:

- the body is the SDK's `error.to_payload()`, exactly `{"code", "message", "status", "requestId"}`;
- the HTTP status is that payload's `status`: the API's status for an API error, `503` for `network_error`, `504` for `timeout`, `502` for `invalid_response` (a 2xx whose body is not JSON, usually from a proxy), and `500` when the error has none, as for `invalid_options` and `io_error` (the body's `status` is then `null`);
- `Content-Type: application/json`.

```json
{
  "code": "TEMPLATE_NOT_FOUND",
  "message": "Template 'does-not-exist' not found in project 'getting-started'.",
  "status": 404,
  "requestId": "req_..."
}
```

Other exceptions go on to Django's own handling. The handler is the innermost middleware, so it answers before any other middleware's `process_exception`. To handle errors yourself, turn it off: set `ERROR_HANDLER` to `False`, as [`error_handler_settings.py`](https://github.com/poli-page/django/blob/main/example-app/snippets/error_handler_settings.py) does.

The app adds the middleware once, at startup; listing it yourself in `MIDDLEWARE` places it where you want it, and it is not added a second time. A later replacement of `MIDDLEWARE`, such as `override_settings(MIDDLEWARE=[...])` or pytest-django's `settings.MIDDLEWARE = [...]` in a test, drops the handler unless the new list includes `"django_poli_page.middleware.PoliPageErrorMiddleware"`.

For a streamed PDF, hand the SDK stream to `pdf_stream_response` instead of opening it inside a generator: an error raised once the body is streaming comes after the `200` is sent, and no handler can answer it.

### Error types

The response helpers do not catch SDK exceptions. Every SDK error is a `PoliPageError`, which carries `code`, `status`, `message`, and `request_id`; the main families you can catch in a view are exported from `poli_page`:

- **API status** — `APIStatusError` and its per-status subclasses, such as `BadRequestError` (400), `AuthenticationError` (401), `PermissionDeniedError` (403), `NotFoundError` (404), `RateLimitError` (429) and `InternalServerError` (5xx). The API answered with an error status.
- **Network / transport** — `APIConnectionError`, and its subclass `APITimeoutError`. No answer arrived in time.
- **Invalid response** — `InvalidResponseError`, code `invalid_response`. A 2xx whose body is not JSON, usually from a proxy or a captive portal; its `status` is that 2xx.
- **Local and download** — a `PoliPageError` with code `invalid_options` (bad input or settings), `io_error` (`render_to_file()` could not write the file) or `DOWNLOAD_FAILED` (the PDF download from its presigned URL failed or timed out).

Catch one in the view when a route needs its own answer, as [`error_views.py`](https://github.com/poli-page/django/blob/main/example-app/snippets/error_views.py) does for a `NotFoundError`.

## Example app

A runnable Django 5 project under [`example-app/`](example-app/) calls the SDK through `django-poli-page`, with an interactive dashboard at `/` and one route for each demo call:

| Route | SDK call |
| --- | --- |
| `GET /render/pdf` | `render.pdf` |
| `GET /render/stream` | `render.pdf_stream` |
| `GET /render/preview` | `render.preview` |
| `POST /render/file` | `render_to_file` |
| `POST /documents` | `render.document` |
| `GET /documents/{id}` | `documents.get` |
| `GET /documents/{id}/thumbnails` | `documents.thumbnails` |
| `GET /documents/{id}/preview` | `documents.preview` |
| `GET /documents/{id}/proof` | `documents.proof` |
| `GET /documents/{id}/verify` | `documents.get`, then `documents.verify` |
| `DELETE /documents/{id}` | `documents.delete` |
| `GET /me` | `auth.whoami` |
| `GET /errors/not-found` | `render.pdf`, on a template that does not exist |

See [`example-app/README.md`](example-app/README.md) for the demo steps and the query parameters.

```bash
cd example-app
uv sync
export POLI_PAGE_API_KEY=pp_sandbox_your_key
uv run python manage.py runserver
```

## Going further

- Streaming large PDFs through `pdf_stream_response`: [Responses](https://poli-page.github.io/django/concepts/responses/).
- Document workflow: the stored-document calls are the SDK's, see its [Methods](https://github.com/poli-page/sdk-python#methods) reference and the [Python SDK documentation](https://poli-page.github.io/sdk-python/); presigned-URL redirects and previews: [Responses](https://poli-page.github.io/django/concepts/responses/).
- Signals: wiring `poli_page_retry` and `poli_page_error` into logging or metrics: [Observability](https://poli-page.github.io/django/production/observability/).
- Swapping the underlying `httpx.Client` for connection-pool tuning or instrumentation: [Configuration](https://poli-page.github.io/django/concepts/configuration/).

## Compatibility

| Package version | `poli-page` SDK | Django | Python |
|---|---|---|---|
| 0.17.x | 0.17.x | 4.2 LTS, 5.0, 5.1, 5.2 LTS, 6.0 | 3.11, 3.12, 3.13 (Django 6.0: 3.12+) |
| 0.15.x | 0.15.x | 4.2 LTS, 5.0, 5.1, 5.2 LTS, 6.0 | 3.11, 3.12, 3.13 (Django 6.0: 3.12+) |
| 0.13.x | 0.13.x | 4.2 LTS, 5.0, 5.1, 5.2 LTS, 6.0 | 3.11, 3.12, 3.13 (Django 6.0: 3.12+) |

`main` is unreleased: it requires `poli-page>=0.29,<0.30`, installed from sdk-python main, and no release is cut from it until the SDK and the API contract are released on one minor. The package shares its major.minor with the Poli Page API and requires the `poli-page` SDK of the same minor (see [RELEASING.md](RELEASING.md#versions)). It follows the Django supported-versions policy; releases drop a Django row when upstream marks it end-of-life.

## Contributing

Run the checks CI runs from the repository root: `uv sync --all-extras`, then `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src tests example-app/tests scripts` and `uv run pytest tests/unit`.

### Contract tests

`example-app/tests/test_contract.py` runs the integration cases (`kind: "impl"`) of the [Poli Page API contract](https://github.com/poli-page/api-contract) against the example app: a local server plays the API, the app's SDK points at it through `POLI_PAGE["BASE_URL"]`, and Django's test client checks each answer. CI runs them against the contract version pinned in `api-contract.pin`. Locally:

```bash
cd example-app
uv sync
POLI_CONTRACT=<path to contract.json> uv run pytest
```

Every `impl` case must pass, and without `POLI_CONTRACT` the test fails. The module also checks the explorer's manifest against the contract's demo calls, with the contract repo's `check-consumer.py`, downloaded with `curl` at the commit `api-contract.pin` names, so a run also needs access to `raw.githubusercontent.com`. It also runs `check-consumer.py docs`: this README and the documentation site must each name every `implDemo` route, and an `api-contract.pin` moved since the last release needs a `CHANGELOG.md` entry. That check reads the release tags, so in a shallow clone, such as CI's, the test clones the repository from GitHub.

## License

Released under the [MIT License](LICENSE).
