# SPDX-License-Identifier: Apache-2.0
"""trailsbi.fabric against a stand-in for the Fabric REST API: a workspace read into a folder."""

from __future__ import annotations

import base64
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

import trailsbi
from trailsbi import fabric

FIXTURES = Path(__file__).parent / "fixtures"
WS = "11111111-1111-1111-1111-111111111111"
MODEL = "22222222-2222-2222-2222-222222222222"
REPORT = "33333333-3333-3333-3333-333333333333"
SECRET = "44444444-4444-4444-4444-444444444444"
WS2 = "55555555-5555-5555-5555-555555555555"  # reports on the Sales workspace's model
THIN = "66666666-6666-6666-6666-666666666666"
BYNAME = "77777777-7777-7777-7777-777777777777"


def _parts(folder: Path, skip=()) -> list:
    return [
        {
            "path": f.relative_to(folder).as_posix(),
            "payload": base64.b64encode(f.read_bytes()).decode(),
            "payloadType": "InlineBase64",
        }
        for f in sorted(folder.rglob("*"))
        if f.is_file() and f.name not in skip
    ]


def _report_parts(conn: str = "") -> list:
    parts = _parts(FIXTURES / "Shop" / "Shop.Report", skip=("definition.pbir",))
    conn = (
        conn
        or f"Data Source=powerbi://api.powerbi.com/v1.0/myorg/Sales;Initial Catalog=Shop;semanticmodelid={MODEL}"
    )
    pbir = {"version": "4.0", "datasetReference": {"byConnection": {"connectionString": conn}}}
    parts.append(
        {
            "path": "definition.pbir",
            "payload": base64.b64encode(json.dumps(pbir).encode()).decode(),
            "payloadType": "InlineBase64",
        }
    )
    return parts


class Api(BaseHTTPRequestHandler):
    calls: list = []
    throttled = False

    def log_message(self, *args):
        pass

    def _send(self, code, body=None, headers=None):
        raw = json.dumps(body).encode() if body is not None else b""
        self.send_response(code)
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        Api.calls.append(("GET", self.path, self.headers.get("Authorization")))
        if self.path == "/v1/workspaces":
            return self._send(
                200,
                {
                    "value": [
                        {"id": WS, "displayName": "Sales"},
                        {"id": WS2, "displayName": "Finance reports"},
                    ]
                },
            )
        if self.path == f"/v1/workspaces/{WS2}/items":
            return self._send(
                200,
                {
                    "value": [
                        {"id": THIN, "type": "Report", "displayName": "Shop thin"},
                        {"id": BYNAME, "type": "Report", "displayName": "Shop by name"},
                    ]
                },
            )
        if self.path == f"/v1/workspaces/{WS}/items":  # two pages
            return self._send(
                200,
                {
                    "value": [
                        {"id": MODEL, "type": "SemanticModel", "displayName": "Shop"},
                        {"id": "n1", "type": "Notebook", "displayName": "ETL"},
                    ],
                    "continuationUri": f"http://{self.headers['Host']}/v1/workspaces/{WS}/items?page=2",
                },
            )
        if self.path == f"/v1/workspaces/{WS}/items?page=2":
            return self._send(
                200,
                {
                    "value": [
                        {"id": REPORT, "type": "Report", "displayName": "Shop report"},
                        {"id": SECRET, "type": "SemanticModel", "displayName": "Locked"},
                    ]
                },
            )
        if self.path == "/v1/operations/op1":
            return self._send(200, {"status": "Succeeded"})
        if self.path == "/v1/operations/op1/result":
            return self._send(200, {"definition": {"parts": _report_parts()}})
        return self._send(404, {"errorCode": "NotFound", "message": self.path})

    def do_POST(self):
        Api.calls.append(("POST", self.path, self.headers.get("Authorization")))
        if self.path == f"/v1/workspaces/{WS}/items/{MODEL}/getDefinition?format=TMDL":
            if not Api.throttled:  # the first call is throttled
                Api.throttled = True
                return self._send(
                    429, {"errorCode": "TooManyRequests", "message": "slow down"}, {"Retry-After": "0"}
                )
            return self._send(
                200, {"definition": {"parts": _parts(FIXTURES / "Shop" / "Shop.SemanticModel")}}
            )
        if self.path == f"/v1/workspaces/{WS}/items/{REPORT}/getDefinition":  # a long-running operation
            host = self.headers["Host"]
            return self._send(202, None, {"Location": f"http://{host}/v1/operations/op1", "Retry-After": "0"})
        if self.path == f"/v1/workspaces/{WS2}/items/{THIN}/getDefinition":
            return self._send(200, {"definition": {"parts": _report_parts()}})
        if self.path == f"/v1/workspaces/{WS2}/items/{BYNAME}/getDefinition":
            conn = "Data Source=powerbi://api.powerbi.com/v1.0/myorg/Sales;Initial Catalog=Shop"
            return self._send(200, {"definition": {"parts": _report_parts(conn)}})
        if self.path == f"/v1/workspaces/{WS}/items/{SECRET}/getDefinition?format=TMDL":
            return self._send(403, {"errorCode": "InsufficientPrivileges", "message": "no write access"})
        return self._send(404, {"errorCode": "NotFound", "message": self.path})


@pytest.fixture
def api():
    Api.calls, Api.throttled = [], False
    server = ThreadingHTTPServer(("127.0.0.1", 0), Api)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}/v1"
    server.shutdown()


def test_download_writes_a_git_folder(api, tmp_path):
    got = fabric.download("sales", tmp_path, token="t0k", api=api, quiet=True)
    ws = tmp_path / "Sales"
    assert got.folder == ws and str(got) == str(ws)
    assert (ws / "Shop.SemanticModel" / "definition" / "tables" / "Sales.tmdl").is_file()
    assert (ws / "Shop report.Report" / "definition" / "report.json").is_file()
    assert got.items == [("SemanticModel", "Shop"), ("Report", "Shop report")]
    # the model it can't read is listed with the reason, and the rest goes on
    assert got.skipped[0][:2] == ("SemanticModel", "Locked") and "403" in got.skipped[0][2]
    # the report is pointed at the model it read, as Git integration writes it
    pbir = json.loads((ws / "Shop report.Report" / "definition.pbir").read_text())
    assert pbir["datasetReference"] == {"byPath": {"path": "../Shop.SemanticModel"}}
    # .platform carries the name Power BI shows and the item's ID
    plat = json.loads((ws / "Shop.SemanticModel" / ".platform").read_text())
    assert plat["metadata"] == {"type": "SemanticModel", "displayName": "Shop"}
    assert plat["config"]["logicalId"] == MODEL
    # every call carried the token; notebooks are never read
    assert all(auth == "Bearer t0k" for _, _, auth in Api.calls)
    assert not any("n1" in path for _, path, _ in Api.calls)


def test_a_token_function_is_called_each_time(api, tmp_path):
    asked = []
    fabric.download(
        WS, tmp_path, token=lambda: asked.append(1) or "fresh", api=api, quiet=True, reports="none"
    )
    assert asked and all(auth == "Bearer fresh" for _, _, auth in Api.calls)


def test_only_the_items_named(api, tmp_path):
    got = fabric.download("Sales", tmp_path, token="t", api=api, quiet=True, models="Sh*")
    assert got.items == [("SemanticModel", "Shop")] and not got.skipped


def test_lineage_reads_the_download(api, tmp_path):
    got = fabric.download("Sales", tmp_path / "ws", token="t", api=api, quiet=True)
    page = trailsbi.lineage(got, output=tmp_path / "out")
    assert page.ok and page.html_path.parent == tmp_path / "out"
    assert "Shop report" in page.output


def test_unknown_workspace(api, tmp_path):
    with pytest.raises(fabric.FabricError, match="No workspace"):
        fabric.download("Finance", tmp_path, token="t", api=api, quiet=True)


def test_no_sign_in_outside_a_notebook(tmp_path):
    with pytest.raises(fabric.FabricError, match="No sign-in"):
        fabric.download("Sales", tmp_path, api="http://127.0.0.1:9/v1", quiet=True)


def test_several_workspaces_join_reports_to_models_in_another(api, tmp_path):
    got = fabric.download(["Sales", "Fin*"], tmp_path, token="t", api=api, quiet=True)
    both = tmp_path / "Multiple workspaces"  # not every name: ten of them make a path too long
    assert got.folder == both and got.workspaces == ["Sales", "Finance reports"]
    assert got.workspace == "Sales + Finance reports"
    assert ("Report", "Finance reports/Shop thin") in got.items
    assert (both / "Sales" / "Shop.SemanticModel" / "definition" / "tables" / "Sales.tmdl").is_file()
    # by the model's ID, and by the workspace and model names when there is no ID
    for name in ("Shop thin", "Shop by name"):
        pbir = json.loads((both / "Finance reports" / f"{name}.Report" / "definition.pbir").read_text())
        assert pbir["datasetReference"] == {"byPath": {"path": "../../Sales/Shop.SemanticModel"}}, name
    page = trailsbi.lineage(got, output=tmp_path / "out")
    # Lineage follows the model into the other workspace's reports ("live: Shop" alone)
    assert page.ok and "Shop thin.Report (uses Shop)" in page.output
    assert "Shop by name.Report (uses Shop)" in page.output


def test_the_same_workspace_twice_is_read_once(api, tmp_path):
    got = fabric.download(["Sales", WS, "sales"], tmp_path, token="t", api=api, quiet=True)
    assert got.workspaces == ["Sales"] and got.folder == tmp_path / "Sales"


def test_a_pattern_that_matches_nothing(api, tmp_path):
    with pytest.raises(fabric.FabricError, match="No workspace matches"):
        fabric.download(["Sales", "HR*"], tmp_path, token="t", api=api, quiet=True)
