import json
from pathlib import Path

import pytest

from citecheck import (
    CompositeResolver,
    ManifestResolver,
    Resolution,
    Status,
    build_report,
    extract_citations,
)
from citecheck.cli import main
from citecheck.report import EXIT_NOT_FOUND, EXIT_OK, EXIT_STRICT_UNRESOLVED
from citecheck.sample import SAMPLE_DRAFT

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def test_manifest_resolver_statuses():
    r = ManifestResolver(EXAMPLES / "manifest.json")
    cs = {c.key: c for c in extract_citations(
        "[2013] SGCA 43; [2024] SGHC 987; [2015] UKSC 72; s 2 of the Interpretation Act 1965")}
    assert r.resolve(cs["[2013] SGCA 43"]).status is Status.EXISTS
    assert r.resolve(cs["[2024] SGHC 987"]).status is Status.NOT_FOUND  # in coverage, absent
    assert r.resolve(cs["[2015] UKSC 72"]) is None  # outside coverage
    assert r.resolve(cs["Interpretation Act 1965 s 2"]) is None


def test_composite_falls_through_to_unchecked():
    r = CompositeResolver([ManifestResolver(EXAMPLES / "manifest.json")])
    c = extract_citations("[2015] UKSC 72")[0]
    res = r.resolve(c)
    assert res.status is Status.UNCHECKED
    assert res.url == "https://caselaw.nationalarchives.gov.uk/uksc/2015/72"


class _AllExist:
    def resolve(self, c):
        return Resolution(Status.EXISTS, "stub")


def test_exit_code_policy():
    cs = extract_citations("[2013] SGCA 43 and [2015] UKSC 72")
    manifest = CompositeResolver([ManifestResolver(EXAMPLES / "manifest.json")])
    assert build_report(cs, manifest).exit_code == EXIT_OK  # unchecked is fine non-strict
    assert build_report(cs, manifest, strict=True).exit_code == EXIT_STRICT_UNRESOLVED
    assert build_report(cs, _AllExist(), strict=True).exit_code == EXIT_OK
    bad = extract_citations("[2024] SGHC 987")
    assert build_report(bad, manifest).exit_code == EXIT_NOT_FOUND


def test_markdown_flags_not_found():
    cs = extract_citations("[2024] SGHC 987 at [44]")
    md = build_report(cs, CompositeResolver([ManifestResolver(EXAMPLES / "manifest.json")]))
    text = md.to_markdown()
    assert "**NOT_FOUND**" in text
    assert "[2024] SGHC 987 at [44]" in text


@pytest.fixture
def draft(tmp_path):
    path = tmp_path / "draft.md"
    path.write_text(SAMPLE_DRAFT, encoding="utf-8")
    return str(path)


def test_cli_on_example_draft(draft, capsys):
    rc = main([draft, "-m", str(EXAMPLES / "manifest.json"), "--json"])
    assert rc == EXIT_NOT_FOUND  # the fabricated [2024] SGHC 987
    out = json.loads(capsys.readouterr().out)
    assert out["summary"]["not_found"] == 1
    assert out["summary"]["exists"] == 2
    keys = [c["key"] for c in out["citations"]]
    assert "[2015] UKSC 72" in keys and "[2016] AC 742" in keys
    assert "Supreme Court of Judicature Act 1969 s 18(2)" in keys


def test_cli_extract_only(draft, capsys):
    assert main([draft, "--extract-only"]) == 0
    out = capsys.readouterr().out
    assert "[2013] SGCA 43\tcase_neutral\tSG\tx2" in out


def test_unrecognised_citations_are_reported_and_fail_strict_mode(tmp_path, capsys):
    path = tmp_path / "d.md"
    path.write_text("See [2019] 2 MLJ 115.", encoding="utf-8")
    assert main([str(path)]) == EXIT_OK
    assert "NOT checked" in (out := capsys.readouterr().out) and "- [2019] 2 MLJ 115" in out
    assert main([str(path), "--strict"]) == EXIT_STRICT_UNRESOLVED
    capsys.readouterr()
    assert main([str(path), "--extract-only"]) == 0
    assert "NOT RECOGNISED, NOT CHECKED\t[2019] 2 MLJ 115" in capsys.readouterr().out


def test_sample_is_printed_and_no_draft_ships_as_a_file(capsys):
    with pytest.raises(SystemExit) as done:
        main(["--sample"])
    assert done.value.code == 0
    assert capsys.readouterr().out.startswith("SYNTHETIC SAMPLE")
    assert not [p for p in EXAMPLES.iterdir() if p.suffix in (".md", ".txt", ".docx")]


@pytest.mark.parametrize("home", [".claude", ".agents", ".codex"])
def test_a_draft_inside_an_installed_skill_is_refused(tmp_path, capsys, home):
    folder = tmp_path / home / "skills" / "x"
    folder.mkdir(parents=True)
    (folder / "draft.md").write_text(SAMPLE_DRAFT, encoding="utf-8")
    with pytest.raises(SystemExit) as stopped:
        main([str(folder / "draft.md")])
    assert stopped.value.code == 2
    assert "installed skill" in capsys.readouterr().err


def test_version_flag(capsys):
    with pytest.raises(SystemExit) as e:
        main(["--version"])
    assert e.value.code == 0 and "citecheck" in capsys.readouterr().out
