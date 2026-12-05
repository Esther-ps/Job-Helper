"""Hook de notebooks sin salidas personales."""

from __future__ import annotations

import json
from pathlib import Path

from job_helper.application.notebook_commit_guard import (
    find_notebook_violations_under,
    notebook_output_violations,
)


def test_notebook_output_violations_clean(tmp_path: Path) -> None:
    nb = tmp_path / "x.ipynb"
    nb.write_text(
        json.dumps(
            {
                "cells": [
                    {
                        "cell_type": "code",
                        "execution_count": None,
                        "outputs": [],
                        "source": [],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    assert notebook_output_violations(nb) == ()


def test_notebook_output_violations_detects_outputs(tmp_path: Path) -> None:
    nb = tmp_path / "dirty.ipynb"
    nb.write_text(
        json.dumps(
            {
                "cells": [
                    {
                        "cell_type": "code",
                        "execution_count": 3,
                        "outputs": [{"output_type": "stream", "text": "secreto"}],
                        "source": [],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    messages = notebook_output_violations(nb)
    assert len(messages) == 2
    assert any("execution_count" in m for m in messages)
    assert any("outputs" in m for m in messages)


def test_find_notebook_violations_under_scans_tree(tmp_path: Path) -> None:
    notebooks = tmp_path / "notebooks"
    notebooks.mkdir()
    clean = notebooks / "ok.ipynb"
    clean.write_text(
        json.dumps({"cells": [{"cell_type": "markdown", "source": []}]}),
        encoding="utf-8",
    )
    assert find_notebook_violations_under(tmp_path) == ()
