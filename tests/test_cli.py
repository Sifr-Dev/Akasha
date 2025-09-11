from __future__ import annotations

import json
from pathlib import Path

import pytest

from akasha.cli import main


@pytest.fixture
def cli_paths(tmp_path: Path) -> dict[str, Path]:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "alpha.md").write_text(
        "---\ntitle: Alpha\ntags: key, protocol\ndate: 2025-01-06\n---\n"
        "# Alpha\n\nThe alpha protocol uses a blue key. It rotates every seven days.\n",
        encoding="utf-8",
    )
    return {
        "corpus": corpus,
        "index": tmp_path / "index.json",
        "out": tmp_path / "results.json",
    }


def build(paths: dict[str, Path]) -> None:
    exit_code = main(["index", "--corpus", str(paths["corpus"]), "--index", str(paths["index"])])
    assert exit_code == 0


def test_index_command_writes_artifact(cli_paths, capsys) -> None:
    build(cli_paths)
    assert cli_paths["index"].is_file()
    output = capsys.readouterr().out
    assert "indexed 1 documents" in output


def test_index_command_json_output(cli_paths, capsys) -> None:
    exit_code = main(
        [
            "index",
            "--corpus",
            str(cli_paths["corpus"]),
            "--index",
            str(cli_paths["index"]),
            "--json",
        ]
    )
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert payload["documents"] == 1
    assert payload["chunks"] >= 1


def test_search_command_json(cli_paths, capsys) -> None:
    build(cli_paths)
    capsys.readouterr()
    exit_code = main(
        [
            "search",
            "blue key",
            "--index",
            str(cli_paths["index"]),
            "--json",
        ]
    )
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert payload["count"] >= 1
    assert payload["results"][0]["doc_id"] == "alpha"


def test_search_command_human_output(cli_paths, capsys) -> None:
    build(cli_paths)
    capsys.readouterr()
    exit_code = main(["search", "blue key", "--index", str(cli_paths["index"])])
    output = capsys.readouterr().out
    assert exit_code == 0
    assert "query: blue key" in output
    assert "score=" in output


def test_ask_command_answered_json(cli_paths, capsys) -> None:
    build(cli_paths)
    capsys.readouterr()
    exit_code = main(
        [
            "ask",
            "What key does the alpha protocol use?",
            "--index",
            str(cli_paths["index"]),
            "--json",
        ]
    )
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert payload["status"] == "answered"
    assert payload["citations"][0]["quote"] == payload["answer"]


def test_ask_command_refusal_and_fail_on_refusal(cli_paths, capsys) -> None:
    build(cli_paths)
    capsys.readouterr()
    exit_code = main(
        ["ask", "quantum flux capacitor", "--index", str(cli_paths["index"]), "--json"]
    )
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert payload["status"] == "refused"

    exit_code = main(
        [
            "ask",
            "quantum flux capacitor",
            "--index",
            str(cli_paths["index"]),
            "--fail-on-refusal",
        ]
    )
    assert exit_code == 3
    assert "REFUSED" in capsys.readouterr().out


def test_eval_command_writes_results(cli_paths, repo_root, capsys) -> None:
    corpus_docs = repo_root / "corpus"
    index = cli_paths["index"]
    assert main(["index", "--corpus", str(corpus_docs), "--index", str(index)]) == 0
    capsys.readouterr()
    exit_code = main(
        [
            "eval",
            "--index",
            str(index),
            "--golden",
            str(repo_root / "eval" / "golden.jsonl"),
            "--out",
            str(cli_paths["out"]),
        ]
    )
    output = capsys.readouterr().out
    assert exit_code == 0
    assert "variant" in output
    assert "hybrid" in output
    results = json.loads(cli_paths["out"].read_text(encoding="utf-8"))
    assert results["variants"]["hybrid"]["determinism"]["identical"] == 26


def test_missing_index_exits_two(tmp_path, capsys) -> None:
    with pytest.raises(SystemExit) as error:
        main(["search", "key", "--index", str(tmp_path / "missing.json")])
    assert error.value.code == 2
    assert "index not found" in capsys.readouterr().err


def test_invalid_chunk_config_exits_two(cli_paths, capsys) -> None:
    exit_code = main(
        [
            "index",
            "--corpus",
            str(cli_paths["corpus"]),
            "--index",
            str(cli_paths["index"]),
            "--window",
            "100",
            "--overlap",
            "100",
        ]
    )
    assert exit_code == 2
    assert "overlap must be smaller" in capsys.readouterr().err
