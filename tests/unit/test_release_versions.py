"""scripts/check_release_versions.py: the release's major.minor against the SDK and the contract."""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet

from django_poli_page import __version__
from scripts import check_release_versions as crv

SHA = "1f705b3ce3e15ff56e2f7b8249c1a2983af2312c"
OTHER_SHA = "0eba96c1ecf9a28b7e259f444f3ca5b7c059d5fd"


@pytest.mark.parametrize(
    ("version", "minor"),
    [("0.13.0", (0, 13)), ("v0.13.4", (0, 13)), ("0.13.0rc1", (0, 13)), ("1.2.3", (1, 2))],
)
def test_release_minor(version: str, minor: tuple[int, int]) -> None:
    assert crv.release_minor(version) == minor


@pytest.mark.parametrize(
    "version", ["0.13", "bad", "v0.13.0;id", "0.13.0.1", "1!0.13.0", "0.13.0+local", ""]
)
def test_release_minor_refuses_what_is_not_x_y_z(version: str) -> None:
    with pytest.raises(crv.CheckError, match=r"is not X\.Y\.Z"):
        crv.release_minor(version)


@pytest.mark.parametrize(
    "line",
    [
        "poli-page>=0.13,<0.14",
        "poli-page>=0.13.0,<0.14",
        "poli-page >= 0.13.2, < 0.14.0",
        "poli-page<0.14,>=0.13",
        "Poli_Page>=0.13,<0.14",
    ],
)
def test_requirement_of_the_minor(line: str) -> None:
    assert crv.requirement_minor(Requirement(line)) == (0, 13)


def test_requirement_of_another_minor_is_read_as_that_minor() -> None:
    assert crv.requirement_minor(Requirement("poli-page>=0.12,<0.13")) == (0, 12)


@pytest.mark.parametrize(
    "line",
    [
        "poli-page",
        "poli-page>=0.13",
        "poli-page>=0.11.0,<2",
        "poli-page>=0.13,<1",
        "poli-page>=0.13,<0.15",
        "poli-page>=0.12,<0.14",
        "poli-page<=0.14,>=0.13",
        "poli-page~=0.13.0",
        "poli-page==0.13.*",
        "poli-page==0.13.0",
        "poli-page>=0.13,<0.14,!=0.13.1",
        "poli-page>=0.13.0rc1,<0.14",
        "poli-page>=0.13,<0.14.1",
        "poli-page>=0.13,<0.14rc1",
        "poli-page>=0.13.0.post1,<0.14",
        "poli-page[extra]>=0.13,<0.14",
        "poli-page>=0.13,<0.14; python_version < '3.12'",
    ],
)
def test_requirement_of_any_other_spelling_is_refused(line: str) -> None:
    assert crv.requirement_minor(Requirement(line)) is None


def test_the_accepted_spelling_means_every_0_13_release_and_nothing_else() -> None:
    spec = SpecifierSet(">=0.13,<0.14")

    assert [v for v in ("0.13.0", "0.13.1", "0.13.99", "0.13.1.post1") if v in spec] == [
        "0.13.0",
        "0.13.1",
        "0.13.99",
        "0.13.1.post1",
    ]
    for outside in ("0.12.9", "0.14.0", "0.14.0rc1", "0.13.0rc1", "1.0.0"):
        assert not spec.contains(outside, prereleases=True), outside


def test_stable_tags_on_the_commit() -> None:
    ls_remote = "\n".join(
        [
            f"{'a' * 40}\trefs/tags/v0.13.0",  # annotated tag object
            f"{SHA}\trefs/tags/v0.13.0^{{}}",
            f"{SHA}\trefs/tags/v0.13.0-dev.1^{{}}",
            f"{SHA}\trefs/tags/v0.12.0",  # lightweight, same commit
            f"{SHA}\trefs/tags/v0.13.0;$(touch pwned)",
            f"{SHA}\trefs/tags/x/v0.13.0",
            f"{SHA}\trefs/tags/v0.13.0.1",
            f"{SHA}\trefs/heads/v0.14.0",
            f"{OTHER_SHA}\trefs/tags/v0.11.0",
            f"{SHA}\trefs/tags/v00.13.0",
            f"{SHA}\trefs/tags/v0.013.0",
            f"{SHA}\trefs/tags/v0.13.00",
        ]
    )

    assert crv.stable_tags(ls_remote, SHA) == ["v0.12.0", "v0.13.0"]


def test_a_tag_with_leading_zeros_is_not_stable() -> None:
    with pytest.raises(crv.CheckError, match="has no stable"):
        crv.check_contract("0.13.0", (0, 13), f"{SHA}\trefs/tags/v00.13.0^{{}}", SHA)


def test_contract_of_the_minor_passes(capsys: pytest.CaptureFixture[str]) -> None:
    crv.check_contract("0.13.0", (0, 13), f"{SHA}\trefs/tags/v0.13.0^{{}}", SHA)

    assert "API contract v0.13.0 (1f705b3c) matches release v0.13.0" in capsys.readouterr().out


def test_contract_of_another_minor_names_both_versions() -> None:
    with pytest.raises(crv.CheckError) as exc_info:
        crv.check_contract("0.14.0", (0, 14), f"{SHA}\trefs/tags/v0.13.0", SHA)

    assert str(exc_info.value) == (
        "release v0.14.0 and the pinned API contract v0.13.0 (1f705b3c) differ in "
        "major.minor: pin the contract v0.14.x, or release v0.13.x"
    )


def test_contract_with_only_a_prerelease_tag_fails() -> None:
    with pytest.raises(crv.CheckError, match=r"1f705b3c has no stable vX\.Y\.Z tag"):
        crv.check_contract("0.13.0", (0, 13), f"{SHA}\trefs/tags/v0.13.0-dev.1", SHA)


# ---------------------------------------------------------------------------
# On a repository layout
# ---------------------------------------------------------------------------


def _manifest(requirement: str) -> str:
    return f'[project]\nname = "x"\ndependencies = ["django>=4.2", "{requirement}"]\n'


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / "example-app").mkdir()
    (tmp_path / "pyproject.toml").write_text(_manifest("poli-page>=0.13,<0.14"))
    (tmp_path / "example-app" / "pyproject.toml").write_text(_manifest("poli-page>=0.13,<0.14"))
    (tmp_path / "api-contract.pin").write_text(f"{SHA} v0.13.0\n")
    (tmp_path / "CHANGELOG.md").write_text("## [Unreleased]\n\n## [0.13.0]\n\n## [0.12.1]\n")
    for name in crv.VERSION_PAGES:
        page = tmp_path / name
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text("Requires the SDK 0.13.x.\n\n| 0.13.x |\n| 0.12.x |\n")
    monkeypatch.setattr(crv, "REPO_ROOT", tmp_path)
    tags = f"{'b' * 40}\trefs/tags/v0.13.0\n{SHA}\trefs/tags/v0.13.0^{{}}\n"
    tags += f"{OTHER_SHA}\trefs/tags/v0.12.0^{{}}\n"
    monkeypatch.setattr(crv, "list_contract_tags", lambda remote: tags)
    return tmp_path


def test_main_passes(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert crv.main(["v0.13.0"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "poli-page>=0.13,<0.14 is required, matching release v0.13.0",
        "README.md and the docs name 0.13",
        "API contract v0.13.0 (1f705b3c) matches release v0.13.0",
    ]


def _fails(capsys: pytest.CaptureFixture[str], argv: list[str]) -> str:
    assert crv.main(argv) == 1
    return capsys.readouterr().err.strip()


def test_main_refuses_an_example_app_on_another_minor(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (repo / "example-app" / "pyproject.toml").write_text(_manifest("poli-page>=0.12,<0.13"))

    assert _fails(capsys, ["v0.13.0"]) == (
        "check-release-versions: release v0.13.0 and the required 'poli-page>=0.12,<0.13' "
        "(example-app/pyproject.toml) differ in major.minor: require poli-page>=0.13,<0.14, "
        "or release v0.12.x"
    )


def test_main_refuses_a_loose_requirement(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (repo / "pyproject.toml").write_text(_manifest("poli-page>=0.11.0,<2"))

    assert _fails(capsys, ["v0.13.0"]) == (
        "check-release-versions: release v0.13.0 needs poli-page>=0.13,<0.14, "
        "but pyproject.toml requires 'poli-page>=0.11.0,<2'"
    )


def test_main_refuses_a_missing_requirement(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (repo / "pyproject.toml").write_text('[project]\nname = "x"\ndependencies = ["django"]\n')

    assert "pyproject.toml does not require poli-page" in _fails(capsys, ["v0.13.0"])


@pytest.mark.parametrize("name", crv.MANIFESTS)
def test_main_refuses_an_sdk_taken_from_git(
    repo: Path, capsys: pytest.CaptureFixture[str], name: str
) -> None:
    source = '[tool.uv.sources]\nPoli_Page = { git = "https://example.test/sdk", rev = "abc" }\n'
    (repo / name).write_text(_manifest("poli-page>=0.13,<0.14") + source)

    assert _fails(capsys, ["v0.13.0"]) == (
        f"check-release-versions: {name} takes poli-page from [tool.uv.sources], not from PyPI: "
        "remove it, then run uv lock"
    )


@pytest.mark.parametrize("name", crv.VERSION_PAGES)
def test_main_refuses_a_page_without_the_release_minor(
    repo: Path, capsys: pytest.CaptureFixture[str], name: str
) -> None:
    (repo / name).write_text("Requires the SDK 1.0.13 or 0.130.\n\n| 0.13.x |\n")

    assert f"{name} does not name 0.13: update" in _fails(capsys, ["v0.13.0"])


def test_main_refuses_a_line_naming_the_previous_minor(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    page = repo / crv.DOCS / "concepts.mdx"
    page.write_text("Since the SDK\n`v0.12.1`.\n")
    (repo / crv.DOCS / "support" / "migration.mdx").write_text("From 0.12 to 0.13.\n")

    assert _fails(capsys, ["v0.13.0"]) == (
        "check-release-versions: release v0.13.0 follows 0.12, which these lines still name:\n"
        f"{crv.DOCS}/concepts.mdx:2: `v0.12.1`."
    )


def test_main_does_not_trust_the_pin_label(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (repo / "api-contract.pin").write_text(f"{OTHER_SHA} v0.13.0\n")

    assert _fails(capsys, ["v0.13.0"]) == (
        "check-release-versions: release v0.13.0 and the pinned API contract v0.12.0 "
        "(0eba96c1) differ in major.minor: pin the contract v0.13.x, or release v0.12.x"
    )


@pytest.mark.parametrize(
    "content",
    [
        "",
        "\n",
        "v0.13.0\n",
        f"{SHA}\n",
        f"{SHA} 0.13.0\n",
        f"{SHA[:12]} v0.13.0\n",
        f"{SHA} v0.13.0 x\n",
    ],
    ids=["empty", "blank", "tag-only", "sha-only", "no-v", "short-sha", "trailing"],
)
def test_main_refuses_a_pin_it_cannot_read(
    repo: Path, capsys: pytest.CaptureFixture[str], content: str
) -> None:
    (repo / "api-contract.pin").write_text(content)

    assert "api-contract.pin: the first line must be" in _fails(capsys, ["v0.13.0"])


def test_main_refuses_a_missing_pin(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (repo / "api-contract.pin").unlink()

    assert "api-contract.pin: the first line must be" in _fails(capsys, ["v0.13.0"])


def test_main_refuses_a_tag_of_another_minor(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert "release v0.14.0 and the required 'poli-page>=0.13,<0.14'" in _fails(capsys, ["v0.14.0"])


def test_the_repository_requires_the_sdk_of_its_own_minor(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # The real manifests, against _version.py: they move together.
    crv.check_sdk(__version__, crv.release_minor(__version__))


def test_sdk_pin_is_the_rev_of_both_manifests() -> None:
    # sdk.pin exists exactly while the manifests install poli-page from git.
    root = Path(__file__).resolve().parents[2]
    pin_file = root / "sdk.pin"
    pin = pin_file.read_text().splitlines()[0] if pin_file.is_file() else None
    for name in ("pyproject.toml", "example-app/pyproject.toml"):
        data = tomllib.loads((root / name).read_text())
        source = data.get("tool", {}).get("uv", {}).get("sources", {}).get("poli-page", {})
        assert source.get("rev") == pin, name
