"""Local stdio MCP server and command-line interface for Windows desktop layouts."""
import argparse
from collections import Counter
import json
import msvcrt
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parent
STATE = Path(os.environ.get("DESKTOP_LAYOUT_STATE", Path(os.environ.get("LOCALAPPDATA", ".")) / "DesktopIconLayoutMCP"))
GAME = re.compile(r"age of empires|plants vs|植物大战僵尸|雀魂|mahjongsoul|双人成行|it takes two|土豆兄弟|brotato|命令与征服|disco elysium|hitman|hollow knight|palworld|文明 vi|civilization vi|titanfall|turmoil|craft launcher|steam$", re.I)


def snapshot(layout=None):
    command = ["powershell.exe", "-NoProfile", "-NonInteractive", "-Sta", "-File", str(ROOT / "desktop.ps1")]
    if layout is not None:
        command.extend(["-Layout", str(layout)])
    result = subprocess.run(command, capture_output=True, encoding="utf-8", errors="replace", timeout=40)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "Windows Shell call failed.")
    return json.loads(result.stdout)


def category(icon, overrides):
    name, identity = icon["name"], icon["id"]
    path = Path(identity)
    suffix = path.suffix.lower()
    if name in overrides:
        return overrides[name]
    if path.is_dir():
        return "folder"
    if suffix in {".lnk", ".url", ".exe", ".appref-ms"} and GAME.search(name):
        return "game"
    if suffix in {".lnk", ".url", ".appref-ms"} or identity.startswith("::{"):
        return "app"
    if suffix == ".exe" and not re.search(r"setup|install", name, re.I):
        return "app"
    return "file"


def plan(state, overrides):
    dx, dy = state["dx"], state["dy"]
    if dx <= 0 or dy <= 0 or not state["icons"]:
        raise ValueError("Desktop grid is unavailable.")
    # Estimate the existing lattice origin from the most common coordinate residues.
    ox = Counter(icon["x"] % dx for icon in state["icons"]).most_common(1)[0][0]
    oy = Counter(icon["y"] % dy for icon in state["icons"]).most_common(1)[0][0]
    cols, rows = (state["width"] - ox) // dx, (state["height"] - oy) // dy
    if any(not 0 <= i["x"] < state["width"] or not 0 <= i["y"] < state["height"] for i in state["icons"]):
        raise ValueError("Some icons are outside the primary work area. This planner supports a single work area.")
    groups = {group: [] for group in ("game", "folder", "app", "file")}
    for icon in state["icons"]:
        groups[category(icon, overrides)].append(icon)
    placed = []
    sizes = {group: len(icons) for group, icons in groups.items()}
    layouts = []
    for left in range(1, cols - 2):
        for right in range(1, cols - left - 2):
            middle = cols - left - right - 2
            widths = {"app": left, "file": right, "game": middle, "folder": middle}
            heights = {group: (sizes[group] + width - 1) // width for group, width in widths.items()}
            if max(heights["app"], heights["file"]) > rows or heights["game"] + heights["folder"] >= rows:
                continue
            score = sum(
                abs(widths[group] * dx - heights[group] * dy) / max(widths[group] * dx, heights[group] * dy)
                for group in groups if sizes[group]
            )
            layouts.append((score, left, right, middle, heights))
    if not layouts:
        raise ValueError("The current grid cannot fit four separated blocks. Smaller desktop icons create more room.")
    _, left, right, middle, heights = min(layouts)
    rectangles = {
        "app": (0, (rows - heights["app"]) // 2, left),
        "file": (cols - right, (rows - heights["file"]) // 2, right),
        "game": (left + 1, 0, middle),
        "folder": (left + 1, rows - heights["folder"], middle),
    }
    for group, (start_x, start_y, width) in rectangles.items():
        ordered = sorted(groups[group], key=lambda i: (i["name"].casefold(), i["id"]))
        for index, icon in enumerate(ordered):
            row, column = divmod(index, width)
            x, y = start_x + column, start_y + row
            placed.append({**icon, "group": group, "x": ox + x * dx, "y": oy + y * dy})
    return placed


def coordinates(icons):
    return {icon["id"]: (icon["x"], icon["y"]) for icon in icons}


def save(path, icons):
    path.write_text(json.dumps(icons, ensure_ascii=False), encoding="utf-8")


def verify(expected, actual):
    wanted = coordinates(expected)
    observed = coordinates(actual)
    if wanted != observed:
        mismatch = sum(observed.get(key) != value for key, value in wanted.items())
        raise RuntimeError(f"Windows returned {mismatch} unexpected icon positions. Check Auto arrange and display scaling.")


def run_action(action, overrides=None):
    if action in {"inspect", "preview"}:
        return execute(action, overrides)
    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE / "layout.lock").open("a+b") as lock:
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise RuntimeError("Another layout change is in progress.") from exc
        return execute(action, overrides)


def execute(action, overrides):
    current = snapshot()
    if action == "inspect":
        return current
    overrides = overrides or {}
    allowed = {"app", "game", "folder", "file"}
    if not isinstance(overrides, dict) or any(v not in allowed for v in overrides.values()):
        raise ValueError("Overrides must map display names to app, game, folder or file.")
    if action == "restore":
        if not (STATE / "last-backup.json").exists():
            raise ValueError("No saved layout is available.")
        target = json.loads((STATE / "last-backup.json").read_text(encoding="utf-8"))
        if coordinates(target).keys() != coordinates(current["icons"]).keys():
            raise ValueError("The icon set changed since the backup. Restore requires the same items.")
    else:
        target = plan(current, overrides)
        if action == "preview":
            return {"groups": dict(Counter(i["group"] for i in target)), "positions": target}
    run_id = uuid.uuid4().hex
    backup = STATE / f"backup-{run_id}.json"
    destination = STATE / f"target-{run_id}.json"
    save(backup, current["icons"])
    save(destination, target)
    try:
        verify(target, snapshot(destination)["icons"])
    except Exception as exc:
        try:
            verify(current["icons"], snapshot(backup)["icons"])
        except Exception as rollback:
            raise RuntimeError(f"{exc} Rollback also failed: {rollback}. Saved positions: {backup}") from rollback
        raise RuntimeError(f"{exc} The previous positions were restored.") from exc
    finally:
        destination.unlink(missing_ok=True)
    if action == "apply":
        os.replace(backup, STATE / "last-backup.json")
    return {"verified": len(target), "action": action}


TOOLS = {
    "preview": "Preview the four-zone Windows desktop icon arrangement.",
    "apply": "Apply and verify the arrangement, saving the previous positions.",
    "restore": "Restore the last saved desktop icon arrangement.",
}
OVERRIDES = {"type": "object", "additionalProperties": {"enum": ["app", "game", "folder", "file"]}}


def dispatch(message):
    name = message["method"]
    params = message.get("params") or {}
    if name == "initialize":
        version = params.get("protocolVersion")
        return {"protocolVersion": version if version in {"2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"} else "2025-06-18",
                "capabilities": {"tools": {}}, "serverInfo": {"name": "desktop-icon-layout", "version": "0.1.0"}}
    if name == "ping":
        return {}
    if name == "tools/list":
        return {"tools": [
            {"name": action, "description": description,
             "inputSchema": {"type": "object", "additionalProperties": False,
                             "properties": {"overrides": OVERRIDES} if action != "restore" else {}},
             "annotations": {"readOnlyHint": action == "preview", "destructiveHint": False, "openWorldHint": False}}
            for action, description in TOOLS.items()]}
    if name == "tools/call" and params.get("name") in TOOLS:
        try:
            result = run_action(params["name"], (params.get("arguments") or {}).get("overrides"))
            return {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}]}
        except Exception as exc:
            return {"isError": True, "content": [{"type": "text", "text": str(exc)}]}
    raise NotImplementedError(name)


def serve():
    for line in sys.stdin.buffer:
        message = None
        try:
            message = json.loads(line)
            if "id" not in message:
                continue
            reply = {"jsonrpc": "2.0", "id": message["id"], "result": dispatch(message)}
        except (ValueError, KeyError, TypeError, NotImplementedError) as exc:
            code = -32601 if isinstance(exc, NotImplementedError) else -32602
            reply = {"jsonrpc": "2.0", "id": message.get("id") if isinstance(message, dict) else None,
                     "error": {"code": code, "message": str(exc)}}
        print(json.dumps(reply), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", nargs="?", default="serve", choices=["serve", "inspect", *TOOLS])
    parser.add_argument("--overrides", type=Path, help="JSON mapping of icon display names to categories")
    args = parser.parse_args()
    if args.action == "serve":
        serve()
    else:
        data = json.loads(args.overrides.read_text(encoding="utf-8-sig")) if args.overrides else None
        print(json.dumps(run_action(args.action, data), indent=2))

