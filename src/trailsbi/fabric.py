# SPDX-License-Identifier: Apache-2.0
"""Reads the semantic models and reports of a Fabric or Power BI workspace into a folder.

The folder is laid out as Fabric's Git integration writes one (``<name>.SemanticModel`` and
``<name>.Report`` folders, TMDL and PBIR), so every TrailsBI command reads it as it reads a Git
checkout::

    from trailsbi import fabric
    folder = fabric.download("Sales")             # in a Fabric notebook: its own sign-in
    trailsbi.lineage(folder).show()
    folder = fabric.download(["Sales", "Shared models"])   # several: reports join models across them

It uses the Fabric REST API's getDefinition (https://learn.microsoft.com/rest/api/fabric/), which
needs read and write permission on each item; items it can't read are skipped and listed. This is
the only part of TrailsBI that makes network calls, and only to api.fabric.microsoft.com (or the
address given as ``api``). Nothing is written to the workspace.
"""

from __future__ import annotations

import base64
import json
import os
import re
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from fnmatch import fnmatch
from pathlib import Path

API = "https://api.fabric.microsoft.com/v1"
SEVERAL = "Multiple workspaces"  # the folder for more than one: all their names make too long a path
KINDS = {"SemanticModel": ".SemanticModel", "Report": ".Report"}
_GUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)
_BAD = re.compile(r'[\\/:*?"<>|\x00-\x1f]+')

__all__ = ["API", "Download", "FabricError", "download", "token_from_notebook"]


class FabricError(RuntimeError):
    """The workspace could not be read: no sign-in, no such workspace, or the API refused."""


@dataclass
class Download:
    """Where a workspace was written, what was read, and what was skipped and why."""

    folder: Path
    workspace: str  # its name, or the names joined with " + " when there are several
    items: list = field(default_factory=list)  # (type, name); "workspace/name" when there are several
    skipped: list = field(default_factory=list)  # (type, name, why)
    workspaces: list = field(default_factory=list)  # the names of the workspaces read

    def __fspath__(self) -> str:  # a Download can be given wherever a path can
        return str(self.folder)

    def __str__(self) -> str:
        return str(self.folder)

    def summary(self) -> str:
        lines = [f"{self.workspace}: {len(self.items)} items read into {self.folder}"]
        lines += [f"  skipped {kind} {name}: {why}" for kind, name, why in self.skipped]
        return "\n".join(lines)


def token_from_notebook() -> str:
    """A token for the Fabric API from the notebook's own sign-in (Fabric and Synapse notebooks)."""
    try:
        import notebookutils  # noqa: PLC0415 - Fabric

        return notebookutils.credentials.getToken("pbi")
    except ImportError:
        pass
    try:
        from notebookutils import mssparkutils  # noqa: PLC0415 - Synapse

        return mssparkutils.credentials.getToken("pbi")
    except ImportError:
        raise FabricError(
            "No sign-in: run this in a Fabric notebook, or give token= (an access token for "
            "https://api.fabric.microsoft.com, such as from azure-identity)."
        ) from None


def _notebook_workspace() -> str:
    try:
        import notebookutils  # noqa: PLC0415

        return notebookutils.runtime.context.get("currentWorkspaceId") or ""
    except (ImportError, AttributeError):
        return ""


class _Client:
    def __init__(self, token, api: str, wait: float):
        self._token = token
        self.api = api.rstrip("/")
        self.wait = wait  # longest wait for one long-running operation, in seconds

    def token(self) -> str:
        return self._token() if callable(self._token) else self._token

    def call(self, method: str, url: str, tries: int = 5):
        """(status, headers, body as JSON or None)."""
        if not url.startswith("http"):
            url = self.api + url
        for attempt in range(tries):
            req = urllib.request.Request(url, method=method, data=b"" if method == "POST" else None)
            req.add_header("Authorization", f"Bearer {self.token()}")
            req.add_header("Accept", "application/json")
            if method == "POST":
                req.add_header("Content-Type", "application/json")
            try:
                with urllib.request.urlopen(req, timeout=120) as resp:
                    raw = resp.read()
                    return resp.status, dict(resp.headers), json.loads(raw) if raw.strip() else None
            except urllib.error.HTTPError as exc:
                raw = exc.read()
                if exc.code == 429 and attempt < tries - 1:  # throttled: wait as told
                    time.sleep(min(float(exc.headers.get("Retry-After") or 5), 60))
                    continue
                raise FabricError(_error(exc.code, raw)) from None
            except urllib.error.URLError as exc:
                raise FabricError(f"Could not reach {url}: {exc.reason}") from None
        raise FabricError(f"{url} kept answering 429 (too many requests).")

    def pages(self, url: str, key: str = "value") -> list:
        out = []
        while url:
            _, _, body = self.call("GET", url)
            out += (body or {}).get(key) or []
            url = (body or {}).get("continuationUri") or ""
        return out

    def definition(self, workspace_id: str, item: dict) -> list:
        """The item's definition parts, following the long-running operation when there is one."""
        url = f"/workspaces/{workspace_id}/items/{item['id']}/getDefinition"
        if item["type"] == "SemanticModel":
            url += "?format=TMDL"
        status, headers, body = self.call("POST", url)
        if status == 202:
            body = self._follow(headers)
        return ((body or {}).get("definition") or {}).get("parts") or []

    def _follow(self, headers: dict):
        location = headers.get("Location") or headers.get("location")
        if not location:
            raise FabricError("The API started a long-running operation but gave no address to follow.")
        deadline = time.monotonic() + self.wait
        while True:
            time.sleep(min(float(headers.get("Retry-After") or headers.get("retry-after") or 2), 10))
            status, headers, body = self.call("GET", location)
            state = str((body or {}).get("status") or "").lower()
            if state == "succeeded":
                _, _, result = self.call("GET", location.rstrip("/") + "/result")
                return result
            if state in ("failed", "undefined"):
                err = (body or {}).get("error") or {}
                raise FabricError(err.get("message") or "The operation failed.")
            if time.monotonic() > deadline:
                raise FabricError(f"Still not done after {int(self.wait)} seconds.")


def _error(code: int, raw: bytes) -> str:
    try:
        body = json.loads(raw)
        what = body.get("message") or (body.get("error") or {}).get("message") or ""
        ident = body.get("errorCode") or (body.get("error") or {}).get("code") or ""
    except (ValueError, AttributeError):
        what, ident = raw[:200].decode("utf-8", "replace"), ""
    hint = {401: " Sign in again.", 403: " getDefinition needs read and write permission on the item."}.get(
        code, ""
    )
    return f"HTTP {code}{' ' + ident if ident else ''}: {what}{hint}".strip()


def _folder_name(name: str) -> str:
    return _BAD.sub("-", name).strip(" .-") or "item"


def _workspaces(client: _Client, workspace) -> list:
    """[(id, name)] of the workspaces named, in the order given; the notebook's own for an empty name.

    Each one is a name or an ID; a name with * matches every workspace this sign-in can see by that
    pattern.
    """
    wanted = [workspace] if isinstance(workspace, str) else list(workspace) or [""]
    visible = None
    out = []
    for given in wanted:
        w = str(given or "").strip() or _notebook_workspace()
        if not w:
            raise FabricError("Say which workspace: its name or ID.")
        if visible is None:
            visible = client.pages("/workspaces")
        if "*" in w:
            hits = [ws for ws in visible if fnmatch(ws.get("displayName", "").lower(), w.lower())]
            if not hits:
                raise FabricError(f'No workspace matches "{w}" that this sign-in can see.')
        else:
            hits = [
                ws
                for ws in visible
                if ws.get("id", "").lower() == w.lower() or ws.get("displayName", "").lower() == w.lower()
            ][:1]
            if not hits and _GUID.match(w):
                hits = [{"id": w, "displayName": w}]
            if not hits:
                raise FabricError(f'No workspace called "{w}" that this sign-in can see.')
        for ws in hits:
            pair = (ws["id"], ws.get("displayName") or ws["id"])
            if pair[0].lower() not in {i.lower() for i, _ in out}:
                out.append(pair)
    return out


def _matches(name: str, wanted) -> bool:
    if not wanted:
        return True

    return any(fnmatch(name.lower(), w.lower()) for w in ([wanted] if isinstance(wanted, str) else wanted))


def download(
    workspace="",
    folder=None,
    *,
    token=None,
    models=None,
    reports=None,
    api: str = API,
    wait: float = 600,
    quiet: bool = False,
) -> Download:
    """Writes the workspace's semantic models and reports into a folder, laid out as Fabric's Git does.

    workspace: its name or ID (default: the workspace the notebook runs in), or a list of them for
    several, such as ["", "Shared models"] for this one and another; * matches names ("Sales*").
    With several, each gets its own subfolder and reports are joined to the models they use in the
    other workspaces read, so Lineage follows a field from a model in one to a report in another.
    folder: where to write (default: a new temporary folder); it gets one subfolder, named after the
    workspace, or "Multiple workspaces" when there are several.
    token: an access token for the Fabric API, or a function that returns one (default: the
    notebook's own sign-in).
    models, reports: names to read, with * wildcards (default: all). Give one of them alone to read
    only that kind.
    """
    client = _Client(token or token_from_notebook, api, wait)
    spaces = _workspaces(client, workspace)
    root = Path(folder) if folder else Path(tempfile.mkdtemp(prefix="trailsbi-fabric-"))
    names = [name for _, name in spaces]
    several = len(spaces) > 1
    target = root / (SEVERAL if several else _folder_name(names[0]))
    target.mkdir(parents=True, exist_ok=True)
    result = Download(target, " + ".join(names), workspaces=names)
    wanted = {"SemanticModel": models, "Report": reports}
    only = {k for k, v in wanted.items() if v} or set(KINDS)
    folders = {}  # item id -> its folder, so reports can point at their model by path
    homes = {}  # workspace name, lowercased -> its folder
    for ws_id, ws_name in spaces:
        home = target / _folder_name(ws_name) if several else target
        home.mkdir(exist_ok=True)  # also when nothing in it can be read: its folder says it was read
        homes[ws_name.lower()] = home
        items = [i for i in client.pages(f"/workspaces/{ws_id}/items") if i.get("type") in only]
        items = [i for i in items if _matches(i.get("displayName", ""), wanted[i["type"]])]
        for item in sorted(items, key=lambda i: (i["type"] != "SemanticModel", i.get("displayName", ""))):
            name = item.get("displayName") or item["id"]
            shown = f"{ws_name}/{name}" if several else name
            if not quiet:
                print(f"Reading {item['type']} {shown}")
            try:
                parts = client.definition(ws_id, item)
            except FabricError as exc:
                result.skipped.append((item["type"], shown, str(exc)))
                continue
            here = home / (_folder_name(name) + KINDS[item["type"]])
            n = 2
            while here in folders.values():  # two items with the same name
                here = home / f"{_folder_name(name)} ({n}){KINDS[item['type']]}"
                n += 1
            _write(here, parts, item)
            folders[item["id"].lower()] = here
            result.items.append((item["type"], shown))
    for here in folders.values():
        if here.suffix == ".Report":
            _point_at_model(here, folders, homes)
    if not quiet:
        print(result.summary())
    return result


def _write(here: Path, parts: list, item: dict) -> None:
    here.mkdir(parents=True, exist_ok=True)
    for part in parts:
        rel = Path(
            *[p for p in str(part.get("path", "")).replace("\\", "/").split("/") if p not in ("", ".", "..")]
        )
        if not rel.parts:
            continue
        data = part.get("payload") or ""
        raw = (
            base64.b64decode(data)
            if part.get("payloadType", "InlineBase64") == "InlineBase64"
            else data.encode()
        )
        (here / rel).parent.mkdir(parents=True, exist_ok=True)
        (here / rel).write_bytes(raw)
    platform = here / ".platform"
    if not platform.exists():  # the name Power BI shows, and the item's ID, as Git integration keeps them
        platform.write_text(
            json.dumps(
                {
                    "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
                    "metadata": {"type": item["type"], "displayName": item.get("displayName", "")},
                    "config": {"version": "2.0", "logicalId": item["id"]},
                },
                indent=2,
            ),
            encoding="utf-8",
        )


def _platform_name(item: Path) -> str:
    try:
        return json.loads((item / ".platform").read_text(encoding="utf-8-sig"))["metadata"][
            "displayName"
        ].lower()
    except (OSError, ValueError, KeyError, TypeError):
        return ""


def _point_at_model(report: Path, folders: dict, homes: dict) -> None:
    """A report bound to a model that was read too is pointed at its folder, as Git integration does.

    The model may be in another of the workspaces read: the connection names it by ID, or by the
    workspace (Data Source ends in /myorg/<workspace>) and the model's name.
    """
    pbir = report / "definition.pbir"
    try:
        data = json.loads(pbir.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return
    ref = data.get("datasetReference") or {}
    conn = str((ref.get("byConnection") or {}).get("connectionString") or "")
    m = re.search(r"semanticmodelid=([0-9a-f-]{36})", conn, re.I)
    model = folders.get(m.group(1).lower()) if m else None
    if not model and not m:  # no ID: a model of that name, in the workspace named or in this one
        name = re.search(r"initial catalog=([^;]+)", conn, re.I)
        source = re.search(r"/myorg/([^;]+)", conn, re.I)
        ws = urllib.parse.unquote(source.group(1)).strip().strip('"').lower() if source else ""
        home = homes.get(ws, report.parent)
        model = next(
            (
                f
                for f in folders.values()
                if name
                and f.suffix == ".SemanticModel"
                and f.parent == home
                and _platform_name(f) == name.group(1).strip().strip('"').lower()
            ),
            None,
        )
    if not model:
        return
    data["datasetReference"] = {"byPath": {"path": Path(os.path.relpath(model, report)).as_posix()}}
    pbir.write_text(json.dumps(data, indent=2), encoding="utf-8")
