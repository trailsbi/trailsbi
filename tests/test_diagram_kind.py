# SPDX-License-Identifier: Apache-2.0
"""The diagram's Details badge names a table's kind as Lineage and the Model list do. Runs the page's own code in Node.js."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from trailsbi.render import page_template


@pytest.mark.parametrize(
    "kind, label",
    [
        ("fieldparam", "Field parameter"),
        ("calcgroup", "Calculation group"),
        ("calc", "Calculated table"),
        ("table", "Table"),
        (None, "Table"),
    ],
)
def test_badge_names_the_kind(tmp_path, kind, label):
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is not installed")
    page = page_template()
    start = page.index("function dTableKind(t) {")
    code = page[start : page.index("}\n", start) + 2]
    harness = tmp_path / "t.js"
    harness.write_text(
        f"{code}\nconsole.log(JSON.stringify(dTableKind({json.dumps({'k': kind})})));\n", encoding="utf-8"
    )
    done = subprocess.run([node, str(harness)], capture_output=True, encoding="utf-8", check=False)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == label
