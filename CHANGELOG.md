# Changelog

All notable changes to `django-poli-page` are documented here. Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); the project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- The README and the docs site's Quick start page list the example app's routes, and the example app's contract test runs `check-consumer.py docs`: every `implDemo` route documented, and a `CHANGELOG.md` entry when `api-contract.pin` moved since the last release.
- A unit test checks that `sdk.pin` equals the `rev` of the `poli-page` git source in both manifests, and that neither exists without the other.

### Changed
- Example app: `GET /documents/{id}/thumbnails` reads `shortSide` (the short side of each page in pixels, the SDK's `short_side`) in place of `width`, which the API deprecates and the route no longer reads. It sends any integer to the API, which owns its bounds (50 to 2000): the route refused a width outside 64 to 1200. The demo page's field follows.
- Docs: the Install, Quick start, Client access, Configuration and Responses pages show code from the files of `example-app/snippets/`, which the example app's tests run, and the README links to those files in place of its Python blocks.
- Docs: the Errors, Observability, Testing and API pages show code from the files of `example-app/snippets/` too. The declarations on the API page are compared with the package's signatures, and the Testing page's tests are tests of the example app, on the Quick start view.
- The version is `0.33.0.dev0`, so the repository test that requires the SDK of the package's own minor holds while `main` requires the unreleased SDK 0.33.
- Moves to the Poli Page API contract at `api-contract.pin` (`5af4731` v0.33.0-dev.2, it was `8388328` v0.23.0): the one of the sdk-python main commit `93251d9` (recorded in `sdk.pin`), which the package and the example app now install from git (`[tool.uv.sources]`, `uv.lock`) until the SDK releases it. The package requires `poli-page>=0.33,<0.34` (it was `>=0.17,<0.18`), in the package and in the example app; the package needs no code change. That contract adds `UNSUPPORTED_FEATURE` (422, not retried: the document uses something the renderer does not support), which the error handler answers like any other API error. A render's diagnostics may now be of kind `ignored-attribute` or `ignored-style`, which the integration passes on as the SDK returns them. `main` is not releasable as it stands: its version is `0.33.0.dev0` and it installs the SDK from git. A release needs a final version, the SDK from PyPI (`[tool.uv.sources]` dropped, `sdk.pin` deleted: see `RELEASING.md`), and the SDK and the contract on that version's minor, the contract on a stable tag.
- Example app: new routes for the SDK calls the contract now covers: `GET /render/preview` (`render.preview`), `GET /documents/<id>/proof` (`documents.proof`), `GET /documents/<id>/verify` (`documents.verify`, on the SHA-256 of the stored PDF; `409` when the API sent none) and `GET /me` (`auth.whoami`), listed in the explorer's manifest. Its contract test now compares a request body where the contract's expectation has one.
- Example app: `GET /documents/<id>/thumbnails` no longer defaults `width` to 240: it sends only the options the query sets, so the API applies its own. A `shortSide` or `format` it refuses answers `400` with the error handler's `{"code": "VALIDATION_ERROR", "message", "status", "requestId"}` body, no longer `{"error": …}`.
- Example app: `POST /documents`, the thumbnails, proof, verify and `/me` routes answer with the API's camelCase names (`pageCount`, `pdfSha256`, `documentId`), no longer the Python SDK's snake_case ones. `POST /documents` answers every field of the descriptor the SDK types, and the thumbnails route answers a bare array of `{page, width, height, contentType, data}` instead of `{count, thumbnails}` with `content_type` and `base64`.
- Example app: the contract test requires every `impl` case to pass and fails without `POLI_CONTRACT`; `tests/contract-skip.json` is gone.
- Example app: the contract test fails on a demo manifest whose calls differ from the contract's demo routes (`implDemo`, plus `render_to_file` and the error one), with the contract repo's `check-consumer.py`.

## [0.17.0] - 2026-12-01

### Changed
- Requires the `poli-page` SDK 0.17 (`poli-page>=0.17,<0.18`) and passes the Poli Page API contract v0.17.0. The API now answers `API_KEY_EXPIRED` (401) for an expired key and `PROJECT_OUT_OF_SCOPE` (403) for a key that does not include the project; neither is retried. `INVALID_API_KEY` also covers a revoked key, a deleted environment and a disabled or deleted service account. The SDK raises these as a `PoliPageError` with that `code`, and the error handler middleware answers them like any other API error, so the package needs no code change.

## [0.15.0] - 2026-11-17

### Changed
- Requires the `poli-page` SDK 0.15 (`poli-page>=0.15,<0.16`) and passes the Poli Page API contract v0.15.0. The contract's integration cases (`impl.*`) are unchanged from v0.13.0.

## [0.13.1] - 2026-11-05

### Added
- `POLI_PAGE['RETRIES']['MAX_RETRIES']`: the number of retries after the first attempt (0 to 10), passed to the SDK as `max_retries`.

### Deprecated
- `POLI_PAGE['RETRIES']['MAX_ATTEMPTS']` is renamed `MAX_RETRIES`. It never counted attempts: it was the SDK's `max_retries`, so `MAX_ATTEMPTS = 3` made up to 4 attempts. The old key keeps its meaning and still works, with a `DeprecationWarning`; setting both to different values raises `ImproperlyConfigured`.

### Fixed
- `tox.ini` now covers Django 6.0 (Python 3.12 and 3.13), as the CI matrix does.

## [0.13.0] - 2026-11-04

First release on PyPI. It requires the `poli-page` SDK 0.13 and passes the Poli Page API contract v0.13.0. The package shares its major.minor with the Poli Page API, so its first version is 0.13.0; a 0.11.0 was prepared and never published. The Changed, Removed and Fixed entries below describe changes made during that line.

### Added
- Django AppConfig with `settings.POLI_PAGE` validation at startup.
- Lazy singleton `django_poli_page.client` (SimpleLazyObject) wrapping the SDK's `PoliPage`.
- HTTP response helpers: `pdf_response`, `pdf_stream_response`, `preview_response`, `document_redirect_response`.
- Django signals (`poli_page_retry`, `poli_page_error`) bridging the SDK's `on_retry` / `on_error` hooks.
- `manage.py poli_page_render` management command for end-to-end smoke testing.
- Example Django 5 project at `example-app/` covering the SDK demo steps, with an interactive dashboard at `/`.
- Error handler, on by default: at startup the app appends `django_poli_page.middleware.PoliPageErrorMiddleware` to `MIDDLEWARE`. A `PoliPageError` a view does not catch answers `application/json` with the SDK's `to_payload()` body, `{code, message, status, requestId}`, and its `status` (`503` for `network_error`, `504` for `timeout`, `502` for `invalid_response`, `500` when the SDK knows no status, as for `invalid_options` and `io_error`). Set `POLI_PAGE["ERROR_HANDLER"] = False` to turn it off.
- `pdf_stream_response` accepts the SDK stream as is (`pdf_stream_response(client.render.pdf_stream(input))`): it enters the stream at once, so a render or download error raises in the view and reaches the error handler, and closes it when the response is done. Any iterable of bytes is still accepted.
- Django 6.0 support: classifier and CI legs (Python 3.12+). CI now also runs Django 5.2 on Python 3.11.
- A change of the `POLI_PAGE` setting (`override_settings` in tests) resets the lazy `client`, so the next access builds it from the new settings.
- Contract tests: `example-app/tests/test_contract.py` runs the integration cases (`impl.*`) of the Poli Page API contract v0.13.0 (`poli-page/api-contract`), including `impl.invalid-response`, against the example app. Dependabot proposes each new contract version.
- Release workflow (`.github/workflows/release.yml`): a `vX.Y.Z` tag runs the test suite against the pinned API contract, publishes the wheel and sdist to PyPI through Trusted Publishing, and creates the GitHub Release. See `RELEASING.md`.
- Release workflow: the version's major.minor must be the pinned API contract's (a stable contract tag on the pinned commit, not the comment next to it) and the required `poli-page` SDK's (`scripts/check_release_versions.py`); the error names both versions.

### Changed
- Requires the `poli-page` SDK 0.13 (`poli-page>=0.13,<0.14`, from PyPI). With it, a 2xx from the API whose body is not JSON (usually from a proxy) raises `InvalidResponseError`, code `invalid_response` (a raw `json.JSONDecodeError` before), which the error handler answers `502`; the SDK's `render_to_file()` raises `io_error` when it cannot write its file (the `OSError` itself before), answered `500` with `"status": null`; and the PDF download is bounded by the `timeout` option (an idle timeout for `render.pdf_stream()`). `manage.py poli_page_render` exits `4` on `invalid_response`.
- `manage.py poli_page_render` writes the PDF with the SDK's `render_to_file()`: an `--output` that is a directory or a file it cannot write is refused with `io_error` (exit `4`) before the render, and the file is replaced atomically once the PDF is complete, so a failed render or write leaves it as it was.
- The live API CI job passes the optional `POLI_PAGE_BASE_URL` secret to the integration test (unset: the SDK default), next to the `pp_sandbox_` key in `POLI_PAGE_API_KEY`.
- CI: the live API job runs on `main` (and on demand) against the production API with the sandbox key from the `POLI_PAGE_API_KEY` secret, and skips with a notice when the key is absent or not a `pp_sandbox_` key.
- **Breaking:** API keys are per environment (`pp_sandbox_…`, `pp_live_…`, or `pp_{environment}_…` for an environment created on Pro+). `AppConfig.ready()` no longer raises `ImproperlyConfigured` on a key that does not start with `pp_test_` or `pp_live_`. A missing `POLI_PAGE` setting or an empty `API_KEY` still raises. Any other key that does not match `pp_{environment}_{32 lowercase hex}` now emits one warning, which shows no part of the key (not even its `pp_{environment}_` prefix), and the app starts anyway: the API decides whether the key is valid. When `API_KEY` is absent, the `POLI_PAGE_API_KEY` env var the SDK falls back to gets the same check.
- **Breaking:** renders carry no template version. The API key's environment selects the published copy of the project. `manage.py poli_page_render` takes `--project` and `--template` and sends a `RenderInput` with no `version`.
- **Breaking:** `preview_response` accepts only a `DocumentPreviewResult` (from `client.documents.preview(id)`).
- The integration test runs only with a `pp_sandbox_…` key.
- Example app: `GET /render/stream` hands the SDK stream to `pdf_stream_response`, so a render error answers the handler's JSON instead of a `200` PDF with an empty body.
- Example app: renders send no `version`, and the error demo is `GET /errors/not-found`. It renders the template `does-not-exist` and lets the error reach the default error handler, which answers `404 TEMPLATE_NOT_FOUND` with the `to_payload()` body. The example project's own error middleware is removed.
- CI installs the SDK from PyPI (no sdk-python checkout), builds and checks the example app, and runs each matrix leg's unit tests on that leg's Django version.

### Removed
- **Breaking:** `manage.py poli_page_render` options `--template-version`, `--preview` and `--html`. The SDK no longer has `render.preview()` or inline templates.
- Example app: `GET /render/preview` with its dashboard button and README row, and `GET /errors/bad-version` (`INVALID_VERSION_FORMAT` no longer exists).

### Fixed
- `pdf_response` / `pdf_stream_response`: the `Content-Disposition` filename is now escaped per RFC 6266 / RFC 9110 (`\` and `"` as quoted-pairs, ASCII fallback included) and stripped of control characters (CR/LF, TAB, DEL, C1), so a filename can no longer break the header or inject parameters.

[Unreleased]: https://github.com/poli-page/django/compare/v0.17.0...HEAD
[0.17.0]: https://github.com/poli-page/django/compare/v0.15.0...v0.17.0
[0.15.0]: https://github.com/poli-page/django/compare/v0.13.1...v0.15.0
[0.13.1]: https://github.com/poli-page/django/compare/v0.13.0...v0.13.1
[0.13.0]: https://github.com/poli-page/django/releases/tag/v0.13.0
