"""The example app against the Poli Page API contract (https://github.com/poli-page/api-contract).

CI copies the pinned `contract.json` with the `poli-page/api-contract` action and sets
`POLI_CONTRACT` to its path. Each `kind: "impl"` case runs against this example app:

- a local HTTP server on 127.0.0.1 answers the case's `responses` in order and records each
  request;
- the app's SDK is pointed at it through the integration's own settings
  (`POLI_PAGE["BASE_URL"]`, with a sandbox test key in `POLI_PAGE["API_KEY"]`);
- the case's `request` goes through Django's test client, and the app's answer (status,
  `Location`, media type, body) and the SDK's recorded requests are compared with `expect`.

The SDK keeps its default retry settings: the cases count its attempts. `kind: "sdk"` cases
are the SDK's own and are ignored here. The answer's JSON is the error handler's
`to_payload()` body, compared as is: no `policy.normalizations` entry applies to it.

Every `impl` case must pass: `test_every_case_passed` compares the ids that passed with the
ids the contract lists. Only a full run of this module is meaningful for it: a run that
selects some cases either deselects it (`-k`) or has it report the others (`--lf`).

The contract repo's `check-consumer.py`, downloaded with `curl` at the commit
`api-contract.pin` names, also checks that the calls of the demo manifest are the contract's
`implDemo`, plus `render_to_file` and the error one, both ways, with the same group and fields,
and that the demo kit under `demo/static/poli-demo/` has that commit's files. Its `docs` command
checks that `README.md` and the docs site each name every `implDemo` route, and that an
`api-contract.pin` moved since the last release has a `CHANGELOG.md` entry.

Locally, from `example-app/`: `POLI_CONTRACT=/path/to/contract.json uv run pytest`. Without
it the module fails.
"""

from __future__ import annotations

import base64
import json
import os
import re
import subprocess
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, cast

import pytest
from django.conf import settings
from django.test import Client, override_settings
from mock_api import (
    MANIFEST_FILE,
    TEST_API_KEY,
    ContractError,
    MockServer,
    RecordedRequest,
    substitute,
)

KNOWN_FORMAT_VERSION = 6
_REPO_ROOT = Path(__file__).resolve().parents[2]
_REPO_URL = "https://github.com/poli-page/django"


def _load_contract(path: str) -> dict[str, Any]:
    try:
        parsed: object = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ContractError(f"POLI_CONTRACT={path} cannot be read as JSON: {exc}") from exc
    if not isinstance(parsed, dict) or "formatVersion" not in parsed:
        raise ContractError(f"{path} is not a contract.json: it has no formatVersion")
    contract = cast(dict[str, Any], parsed)
    if contract["formatVersion"] != KNOWN_FORMAT_VERSION:
        raise ContractError(
            f"contract.json formatVersion {contract['formatVersion']!r} is not supported "
            f"(this test reads format {KNOWN_FORMAT_VERSION}): update tests/test_contract.py"
        )
    return contract


# ---------------------------------------------------------------------------
# Comparing one case
# ---------------------------------------------------------------------------

_UUID_V4 = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")


def _describe_requests(
    recorded: Sequence[RecordedRequest], expected: Sequence[Mapping[str, Any]]
) -> list[dict[str, Any]]:
    """The recorded requests in the shape of `expect.requests`.

    A field that breaks the expectation keeps the observed value, so the diff shows it. A
    request body is described (as `json`) only where the expectation at that position has one.
    """
    first_key: str | None = None
    out: list[dict[str, Any]] = []
    for position, req in enumerate(recorded):
        authorization = req.headers.get("authorization")
        if authorization is None:
            auth = "none"
        elif authorization == f"Bearer {TEST_API_KEY}":
            auth = "bearer"
        else:
            auth = f"unexpected Authorization: {authorization}"
        key = req.headers.get("idempotency-key")
        if key is None:
            idempotency_key = "absent"
        elif not _UUID_V4.match(key):
            idempotency_key = f"not a lowercase UUID v4: {key}"
        else:
            first_key = first_key or key
            idempotency_key = "stable" if key == first_key else f"changed: {first_key} then {key}"
        described: dict[str, Any] = {
            "method": req.method,
            "path": req.path,
            "auth": auth,
            "idempotencyKey": idempotency_key,
        }
        if position < len(expected) and "json" in expected[position]:
            try:
                described["json"] = json.loads(req.body)
            except ValueError:
                described["json"] = f"body is not JSON: {req.body[:200]!r}"
        out.append(described)
    return out


def _media_type(content_type: str | None) -> str | None:
    """The media type of a Content-Type, without parameters such as charset."""
    if content_type is None:
        return None
    return content_type.split(";", 1)[0].strip().lower()


def _run_case(case: Mapping[str, Any]) -> None:
    substitute(case, "http://127.0.0.1")  # an unknown placeholder fails before any request
    server = MockServer(cast(list[Mapping[str, Any]], case["responses"]))
    try:
        request = cast(Mapping[str, Any], substitute(case["request"], server.origin))
        poli_page = {**settings.POLI_PAGE, "API_KEY": TEST_API_KEY, "BASE_URL": server.origin}
        # Changing POLI_PAGE makes django-poli-page build its client from these settings.
        with override_settings(POLI_PAGE=poli_page):
            response = Client(raise_request_exception=False).generic(
                cast(str, request["method"]), cast(str, request["path"])
            )
            body = response.getvalue()  # joins the chunks of a streamed answer
            response.close()
    finally:
        server.close()
    if server.errors:
        raise server.errors[0]

    expect = cast(dict[str, Any], substitute(case["expect"], server.origin))
    actual: dict[str, Any] = {"status": response.status_code}
    if "location" in expect:
        actual["location"] = response.get("Location")
    if "contentType" in expect:
        actual["contentType"] = _media_type(response.get("Content-Type"))
    if "base64" in expect:
        actual["base64"] = base64.b64encode(body).decode()
    if "text" in expect:
        actual["text"] = body.decode(errors="replace")
    if "json" in expect:
        try:
            actual["json"] = json.loads(body)
        except ValueError:
            actual["json"] = f"body is not JSON: {body[:200]!r}"
    if "requests" in expect:
        actual["requests"] = _describe_requests(server.requests, expect["requests"])
    assert actual == expect


# ---------------------------------------------------------------------------
# Suite
# ---------------------------------------------------------------------------

_CONTRACT_PATH = os.environ.get("POLI_CONTRACT")

if not _CONTRACT_PATH:

    def test_poli_contract_is_set() -> None:
        pytest.fail(
            "POLI_CONTRACT is not set: set it to the path of the contract.json of the commit "
            "api-contract.pin names"
        )

else:
    CONTRACT = _load_contract(_CONTRACT_PATH)
    CONTRACT_FILE = Path(_CONTRACT_PATH).resolve()  # the docs check runs from the root
    ALL_CASES = cast(list[dict[str, Any]], CONTRACT["cases"])
    IMPL_CASES = [c for c in ALL_CASES if c.get("kind") == "impl"]
    PASSED: set[str] = set()

    def test_contract_has_impl_cases_and_known_kinds() -> None:
        assert IMPL_CASES, 'the contract has no kind "impl" case'
        unknown = [c.get("kind") for c in ALL_CASES if c.get("kind") not in ("sdk", "impl")]
        assert unknown == [], 'case kinds other than "sdk" and "impl"'

    @pytest.mark.parametrize("case", [pytest.param(c, id=c["id"]) for c in IMPL_CASES])
    def test_case(case: dict[str, Any]) -> None:
        _run_case(case)
        PASSED.add(case["id"])

    def test_every_case_passed() -> None:
        expected = {c["id"] for c in IMPL_CASES}
        assert sorted(PASSED ^ expected) == [], "impl cases that did not pass or were not run"

    @pytest.fixture(scope="module")
    def check_consumer(tmp_path_factory: pytest.TempPathFactory) -> Path:
        """The contract repo's `check-consumer.py`, at the commit `api-contract.pin` names."""
        pin = _REPO_ROOT / "api-contract.pin"
        commit = pin.read_text(encoding="utf-8").split()[0]
        url = f"https://raw.githubusercontent.com/poli-page/api-contract/{commit}/check-consumer.py"
        script = tmp_path_factory.mktemp("mirror") / "check-consumer.py"
        retry = ["--retry", "12", "--retry-delay", "5", "--retry-max-time", "90"]
        subprocess.run(["curl", "-fsSL", *retry, "-o", str(script), url], check=True)
        return script

    def _check(script: Path, *args: str, **env: str) -> tuple[int, str]:
        run = subprocess.run(
            [sys.executable, str(script), *args],
            cwd=_REPO_ROOT,
            env={**os.environ, **env},
            capture_output=True,
            text=True,
            check=False,
        )
        return run.returncode, run.stdout + run.stderr

    def test_demo_manifest_equals_impl_demo(check_consumer: Path) -> None:
        assert _check(check_consumer, "manifest", str(MANIFEST_FILE)) == (0, "")

    def test_sdk_pin_tests_the_pinned_contract(check_consumer: Path) -> None:
        assert _check(check_consumer, "pins", "--sdk", "poli-page/sdk-python") == (0, "")

    def test_extra_demo_route_fails(check_consumer: Path, tmp_path: Path) -> None:
        manifest = json.loads(MANIFEST_FILE.read_text(encoding="utf-8"))
        manifest["calls"].append(
            {"call": "documents.get", "method": "GET", "route": "/left/behind"}
        )
        extended = tmp_path / "demo-manifest.json"
        extended.write_text(json.dumps(manifest), encoding="utf-8")

        assert _check(check_consumer, "manifest", str(extended)) == (
            1,
            f"{extended}: not in the contract: documents.get GET /left/behind\n",
        )

    @pytest.fixture(scope="module")
    def release_history(tmp_path_factory: pytest.TempPathFactory) -> str:
        """The git directory `check-consumer.py docs` reads the release tags from.

        The repo's own, unless it is shallow, as CI's checkout is: then that of a full clone.
        """
        shallow, git_dir = subprocess.run(
            ["git", "rev-parse", "--is-shallow-repository", "--absolute-git-dir"],
            cwd=_REPO_ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.splitlines()
        if shallow == "false":
            return git_dir
        clone = tmp_path_factory.mktemp("history")
        command = ["git", "clone", "--quiet", "--no-checkout", _REPO_URL, str(clone)]
        subprocess.run(command, check=True, timeout=120)
        return str(clone / ".git")

    def _check_docs(script: Path, history: str, contract: Path) -> tuple[int, str]:
        return _check(script, "docs", GIT_DIR=history, POLI_CONTRACT=str(contract))

    def test_docs_cover_every_demo_route(check_consumer: Path, release_history: str) -> None:
        assert _check_docs(check_consumer, release_history, CONTRACT_FILE) == (0, "")

    def test_undocumented_demo_route_fails(
        check_consumer: Path, release_history: str, tmp_path: Path
    ) -> None:
        route = {"method": "GET", "path": "/left/behind"}
        contract = {**CONTRACT, "implDemo": {**CONTRACT["implDemo"], "documents.get": route}}
        extended = tmp_path / "contract.json"
        extended.write_text(json.dumps(contract), encoding="utf-8")
        commit = (_REPO_ROOT / "api-contract.pin").read_text(encoding="utf-8").split()[0]

        # The extended copy is itself refused: `docs` wants the pinned contract.
        assert _check_docs(check_consumer, release_history, extended) == (
            1,
            "README.md: GET /left/behind is not documented\n"
            "docs/src/content/docs: GET /left/behind is not documented\n"
            f"{extended} is not the contract.json of poli-page/api-contract at {commit}\n",
        )
