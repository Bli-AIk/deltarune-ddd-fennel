#!/usr/bin/env python3
"""
Hyprland 0.57+ (Lua dispatcher) dwindle workspace orchestrator for Love2D + Fennel.

Layout (adapts all panes around the game window's native resolution Gw x Gh):
  +-----------------------------------+-----------------------+
  |  Editor (love-ws-editor)          |  AI (love-ws-ai)      |
  |  W - Gw, ~68% H                   |  Gw, H - Gh           |
  +-----------------+-----------------+-----------------------+
  |  REPL           |  Terminal       |  Love2D Game Window   |
  |  (love-ws-repl) |  (love-ws-term) |  exact Gw x Gh        |
  +-----------------+-----------------+-----------------------+

Also provides a zero-polling event watchdog (`watch` mode) via Hyprland's
.socket2.sock that automatically restores any closed managed pane (Editor, AI,
REPL, Terminal) in-place while leaving the Love2D game window under game/REPL
control.
"""

from __future__ import annotations

import fcntl
import json
import os
import re
import signal
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
LOG_PATH = Path("/tmp/love-ws-hypr.log")

CLS_EDITOR = "love-ws-editor"
CLS_AI = "love-ws-ai"
CLS_REPL = "love-ws-repl"
CLS_TERM = "love-ws-term"
MANAGED_CLASSES = {CLS_EDITOR, CLS_AI, CLS_REPL, CLS_TERM}


def log(msg: str) -> None:
    ts = time.strftime("%H:%M:%S")
    with LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(f"[{ts}] {msg}\n")


def pid_file(ws_id: int) -> Path:
    return Path(f"/tmp/love-ws-watch-{ws_id}.pid")


def hyprctl_json(cmd: str) -> Any:
    out = subprocess.check_output(["hyprctl", "-j", *cmd.split()], text=True)
    return json.loads(out)


def lua_dispatch(expr: str) -> bool:
    """Run a Hyprland 0.57+ Lua dispatcher expression via `hyprctl dispatch`."""
    res = subprocess.run(
        ["hyprctl", "dispatch", expr],
        text=True,
        capture_output=True,
        check=False,
    )
    out = (res.stdout + res.stderr).strip()
    if res.returncode != 0 or out.startswith("error:"):
        log(f"dispatch FAILED ({expr}): {out}")
        return False
    return True


def focus_workspace(ws_id: int) -> None:
    lua_dispatch(f"hl.dsp.focus({{ workspace = {ws_id} }})")


def focus_addr(addr: str) -> None:
    lua_dispatch(f"hl.dsp.focus({{ window = 'address:{addr}' }})")


def close_addr(addr: str) -> None:
    lua_dispatch(f"hl.dsp.window.close({{ window = 'address:{addr}' }})")


def tile_addr(addr: str) -> None:
    lua_dispatch(f"hl.dsp.window.float({{ action = 'tile', window = 'address:{addr}' }})")


def preselect(direction: str) -> None:
    lua_dispatch(f"hl.dsp.layout('preselect {direction}')")


def move_to_workspace(addr: str, workspace: int | str) -> None:
    ws_expr = str(workspace) if isinstance(workspace, int) else f"'{workspace}'"
    lua_dispatch(
        f"hl.dsp.window.move({{ window = 'address:{addr}', workspace = {ws_expr}, silent = true }})"
    )


def get_bool_option(opt: str, default: bool = True) -> bool:
    try:
        out = subprocess.check_output(["hyprctl", "getoption", opt], text=True)
        return "bool: true" in out
    except subprocess.CalledProcessError:
        return default


def get_cursor_pos() -> tuple[int, int] | None:
    try:
        d = hyprctl_json("cursorpos")
        return (int(d["x"]), int(d["y"]))
    except Exception:
        return None


def move_cursor(x: int, y: int) -> None:
    lua_dispatch(f"hl.dsp.cursor.move({{ x = {int(x)}, y = {int(y)} }})")


@contextmanager
def no_animations():
    """Temporarily disable animations & cursor warps, and restore cursor position afterwards."""
    was_anim = get_bool_option("animations:enabled", True)
    was_no_warps = get_bool_option("cursor:no_warps", False)
    cursor_before = get_cursor_pos()

    cfg_parts: list[str] = []
    if was_anim:
        cfg_parts.append("animations = { enabled = false }")
    if not was_no_warps:
        cfg_parts.append("cursor = { no_warps = true }")
    if cfg_parts:
        lua_dispatch("function() hl.config({ " + ", ".join(cfg_parts) + " }) end")

    try:
        yield
    finally:
        if cursor_before is not None:
            move_cursor(*cursor_before)
        restore_parts: list[str] = []
        if was_anim:
            restore_parts.append("animations = { enabled = true }")
        if not was_no_warps:
            restore_parts.append("cursor = { no_warps = false }")
        if restore_parts:
            lua_dispatch("function() hl.config({ " + ", ".join(restore_parts) + " }) end")


def resize_delta(addr: str, dx: int, dy: int) -> None:
    if dx == 0 and dy == 0:
        return
    lua_dispatch(
        f"hl.dsp.window.resize({{ window = 'address:{addr}', x = {int(dx)}, y = {int(dy)}, relative = true }})"
    )


def parse_game_resolution() -> tuple[int, int]:
    """Read game window size from env (GAME_W/GAME_H) or conf.lua."""
    w = int(os.environ.get("GAME_W", "0") or 0)
    h = int(os.environ.get("GAME_H", "0") or 0)
    conf_path = ROOT / "conf.lua"
    if (w <= 0 or h <= 0) and conf_path.is_file():
        text = conf_path.read_text(encoding="utf-8", errors="ignore")
        mw = re.search(r"t\.window\.width\s*=\s*(\d+)", text)
        mh = re.search(r"t\.window\.height\s*=\s*(\d+)", text)
        if w <= 0 and mw:
            w = int(mw.group(1))
        if h <= 0 and mh:
            h = int(mh.group(1))
    return (w or 800, h or 600)


def parse_game_title() -> str:
    conf_path = ROOT / "conf.lua"
    if conf_path.is_file():
        text = conf_path.read_text(encoding="utf-8", errors="ignore")
        mt = re.search(r't\.window\.title\s*=\s*["\']([^"\']+)["\']', text)
        if mt:
            return mt.group(1)
    return "love2d-fennel"


def clients_in_workspace(ws_id: int) -> list[dict[str, Any]]:
    return [c for c in hyprctl_json("clients") if c.get("workspace", {}).get("id") == ws_id]


def find_by_class(clients: list[dict[str, Any]], cls: str) -> dict[str, Any] | None:
    for c in clients:
        if c.get("class") == cls or c.get("initialClass") == cls:
            return c
    return None


def find_game_client(clients: list[dict[str, Any]], game_title: str) -> dict[str, Any] | None:
    for c in clients:
        cls = (c.get("class") or "").lower()
        init_cls = (c.get("initialClass") or "").lower()
        title = c.get("title") or ""
        if cls in ("love", "org.love2d.love") or init_cls in ("love", "org.love2d.love"):
            return c
        if game_title and title == game_title and c.get("class") not in MANAGED_CLASSES:
            return c
    return None


def wait_for_client(ws_id: int, predicate, timeout: float = 8.0) -> dict[str, Any] | None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        for c in clients_in_workspace(ws_id):
            if predicate(c):
                return c
        time.sleep(0.08)
    return None


def spawn_kitty(cls: str, title: str, cmd: list[str] | None = None) -> None:
    args = ["kitty", "--class", cls, "--title", title, "--directory", str(ROOT)]
    if cmd:
        args.extend(cmd)
    subprocess.Popen(
        args,
        cwd=str(ROOT),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def spawn_managed(ws_id: int, cls: str, delay_love: bool = True) -> dict[str, Any] | None:
    if cls == CLS_EDITOR:
        spawn_kitty(CLS_EDITOR, "Editor (evil-helix)", ["hx", "game.fnl"])
    elif cls == CLS_AI:
        spawn_kitty(CLS_AI, "AI Assistant")
    elif cls == CLS_TERM:
        spawn_kitty(CLS_TERM, "Terminal")
    elif cls == CLS_REPL:
        delay = "0.45" if delay_love else "0"
        spawn_kitty(
            CLS_REPL,
            "Fennel REPL (Love2D)",
            ["env", f"HYPR_WS_ID={ws_id}", f"REPL_INITIAL_DELAY={delay}", "./scripts/repl-loop.sh"],
        )
    return wait_for_client(ws_id, lambda c: c.get("class") == cls)


def get_monitor_usable_height(ws_id: int) -> int:
    monitors = hyprctl_json("monitors")
    mon = next((m for m in monitors if m.get("activeWorkspace", {}).get("id") == ws_id), None)
    if not mon and monitors:
        mon = monitors[0]
    if not mon:
        return 1360
    scale = float(mon.get("scale", 1.0) or 1.0)
    h = int(mon["height"] / scale)
    reserved = mon.get("reserved", [0, 0, 0, 0])
    return h - int(reserved[1]) - int(reserved[3])


def align_layout(ws_id: int, focus_editor: bool = True) -> None:
    game_w, game_h = parse_game_resolution()
    game_title = parse_game_title()

    clients = clients_in_workspace(ws_id)
    game = find_game_client(clients, game_title)

    # Ensure game window is tiled
    if game and game.get("floating"):
        tile_addr(game["address"])
        time.sleep(0.1)

    usable_h = get_monitor_usable_height(ws_id)
    target_editor_h = int(usable_h * 0.68)

    # Closed-loop exact alignment (up to 3 passes) using top-left (editor) and top-right (ai)
    # whose right/bottom split edges always move predictably with +x / +y.
    for _ in range(3):
        clients = clients_in_workspace(ws_id)
        editor = find_by_class(clients, CLS_EDITOR)
        ai = find_by_class(clients, CLS_AI)
        game = find_game_client(clients, game_title)

        changed = False

        # 1. Right column width == game_w (adjust by changing left column / editor width)
        right_ref = game or ai
        if editor and right_ref:
            cur_rw = right_ref["size"][0]
            dw = game_w - cur_rw
            if abs(dw) > 2:
                resize_delta(editor["address"], -dw, 0)
                changed = True

        # 2. Bottom-right game height == game_h (adjust by changing top-right AI height)
        if ai and game:
            cur_gh = game["size"][1]
            dh = game_h - cur_gh
            if abs(dh) > 2:
                resize_delta(ai["address"], 0, -dh)
                changed = True

        # 3. Left column top (editor) height == ~68% usable height
        if editor:
            cur_eh = editor["size"][1]
            deh = target_editor_h - cur_eh
            if abs(deh) > 2:
                resize_delta(editor["address"], 0, deh)
                changed = True

        if not changed:
            break
        time.sleep(0.025)

    if focus_editor:
        editor = find_by_class(clients_in_workspace(ws_id), CLS_EDITOR)
        if editor:
            focus_addr(editor["address"])


def stop_watchdog(ws_id: int) -> None:
    pf = pid_file(ws_id)
    if not pf.is_file():
        return
    try:
        old_pid = int(pf.read_text().strip())
        if old_pid != os.getpid():
            os.kill(old_pid, signal.SIGTERM)
    except (ValueError, ProcessLookupError, PermissionError):
        pass
    try:
        pf.unlink(missing_ok=True)
    except OSError:
        pass


def launch_watchdog(ws_id: int) -> None:
    stop_watchdog(ws_id)
    subprocess.Popen(
        [sys.executable, str(Path(__file__).resolve()), "watch", str(ws_id)],
        cwd=str(ROOT),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def repack_tree(ws_id: int, focus_editor: bool = True) -> None:
    """Losslessly rebuild the exact dwindle binary tree in ws_id without closing any process.

    Serialized with a per-workspace flock so watchdog and manual triggers never collide.
    Temporarily disables Hyprland animations & cursor warps while stepping through
    the park/re-insert sequence so dwindle updates each node accurately without flying panes.
    """
    lock_path = Path(f"/tmp/love-ws-repack-{ws_id}.lock")
    with lock_path.open("w") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        _repack_tree_locked(ws_id, focus_editor=focus_editor)


def _repack_tree_locked(ws_id: int, focus_editor: bool = True) -> None:
    game_title = parse_game_title()
    park_ws = f"special:love-repack-{ws_id}"
    prev_ws = hyprctl_json("activeworkspace").get("id")
    switched = prev_ws != ws_id

    with no_animations():
        if switched:
            focus_workspace(ws_id)
            time.sleep(0.03)

        all_clients = hyprctl_json("clients")
        clients = [
            c for c in all_clients
            if c.get("workspace", {}).get("id") == ws_id
            or c.get("workspace", {}).get("name") == park_ws
        ]
        editor = find_by_class(clients, CLS_EDITOR)
        ai = find_by_class(clients, CLS_AI)
        term = find_by_class(clients, CLS_TERM)
        repl = find_by_class(clients, CLS_REPL)
        game = find_game_client(clients, game_title)

        if game and game.get("floating"):
            tile_addr(game["address"])
            time.sleep(0.03)

        to_park = [c for c in (ai, term, repl, game) if c is not None]

        # Park non-editor panes so only Editor remains in ws_id
        for c in to_park:
            if c.get("workspace", {}).get("name") != park_ws:
                move_to_workspace(c["address"], park_ws)
        if to_park:
            time.sleep(0.05)

        # Re-insert in exact dwindle tree order
        if editor:
            ed_addr = editor["address"]
            if editor.get("workspace", {}).get("id") != ws_id:
                move_to_workspace(ed_addr, ws_id)
                time.sleep(0.03)
            if ai:
                focus_addr(ed_addr)
                preselect("r")
                move_to_workspace(ai["address"], ws_id)
                time.sleep(0.03)
            if term:
                focus_addr(ed_addr)
                preselect("d")
                move_to_workspace(term["address"], ws_id)
                time.sleep(0.03)
            if repl:
                anchor_addr = term["address"] if term else ed_addr
                focus_addr(anchor_addr)
                preselect("l" if term else "d")
                move_to_workspace(repl["address"], ws_id)
                time.sleep(0.03)
            if game:
                anchor_addr = ai["address"] if ai else ed_addr
                focus_addr(anchor_addr)
                preselect("d" if ai else "r")
                move_to_workspace(game["address"], ws_id)
                time.sleep(0.03)

        align_layout(ws_id, focus_editor=focus_editor)

        if switched and prev_ws is not None:
            focus_workspace(prev_ws)


def restore_missing_pane(ws_id: int, cls: str) -> None:
    """Restore a single closed managed pane and losslessly rebuild the exact dwindle tree."""
    game_title = parse_game_title()
    prev_ws = hyprctl_json("activeworkspace").get("id")
    switched = prev_ws != ws_id
    if switched:
        focus_workspace(ws_id)
        time.sleep(0.06)

    clients = clients_in_workspace(ws_id)
    if find_by_class(clients, cls):
        return

    game = find_game_client(clients, game_title)
    log(f"Restoring {cls} in workspace {ws_id}")
    spawn_managed(ws_id, cls, delay_love=(cls == CLS_REPL and game is None))

    if cls == CLS_REPL and not game:
        wait_for_client(
            ws_id, lambda c: find_game_client([c], game_title) is not None, timeout=6.0
        )

    repack_tree(ws_id, focus_editor=False)

    if switched and prev_ws is not None:
        focus_workspace(prev_ws)


def watch_workspace(ws_id: int) -> None:
    """Listen on Hyprland's .socket2.sock and auto-restore any closed managed pane."""
    pf = pid_file(ws_id)
    pf.write_text(str(os.getpid()))

    def handle_sigterm(_signum, _frame):
        pf.unlink(missing_ok=True)
        log(f"Watchdog stopped for workspace {ws_id}")
        sys.exit(0)

    signal.signal(signal.SIGTERM, handle_sigterm)
    signal.signal(signal.SIGINT, handle_sigterm)

    runtime_dir = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    sig = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE", "")
    sock_path = Path(runtime_dir) / "hypr" / sig / ".socket2.sock"
    if not sock_path.exists():
        log(f"socket2 not found: {sock_path}")
        pf.unlink(missing_ok=True)
        sys.exit(1)

    game_title = parse_game_title()
    tracked: dict[str, str] = {}

    def refresh_tracked() -> None:
        tracked.clear()
        for c in clients_in_workspace(ws_id):
            cls = c.get("class")
            if cls in MANAGED_CLASSES:
                tracked[c["address"].removeprefix("0x")] = cls

    refresh_tracked()
    log(f"Watchdog started for workspace {ws_id}, tracking {tracked}")

    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.connect(str(sock_path))
        buf = ""
        while True:
            data = s.recv(4096)
            if not data:
                break
            buf += data.decode("utf-8", errors="ignore")
            while "\n" in buf:
                line, buf = buf.split("\n", 1)
                if line.startswith("openwindow>>"):
                    parts = line[len("openwindow>>"):].split(",", 3)
                    if len(parts) >= 4:
                        addr, ws_str, cls, title = parts
                        if ws_str == str(ws_id):
                            if cls in MANAGED_CLASSES:
                                tracked[addr] = cls
                            elif cls.lower() in ("love", "org.love2d.love") or title == game_title:
                                time.sleep(0.15)
                                repack_tree(ws_id, focus_editor=False)
                                refresh_tracked()
                elif line.startswith("closewindow>>"):
                    addr = line[len("closewindow>>"):].strip()
                    cls = tracked.pop(addr, None)
                    if cls:
                        time.sleep(0.12)
                        restore_missing_pane(ws_id, cls)
                        refresh_tracked()


def start_workspace(ws_id: int, launcher_addr: str | None) -> None:
    log(f"start_workspace ws={ws_id} launcher={launcher_addr}")
    stop_watchdog(ws_id)

    game_title = parse_game_title()
    focus_workspace(ws_id)
    time.sleep(0.08)

    clients = clients_in_workspace(ws_id)
    editor = find_by_class(clients, CLS_EDITOR)
    ai = find_by_class(clients, CLS_AI)
    term = find_by_class(clients, CLS_TERM)
    repl = find_by_class(clients, CLS_REPL)
    game = find_game_client(clients, game_title)

    # 1. Editor (top-left)
    if not editor:
        editor = spawn_managed(ws_id, CLS_EDITOR)

    # Close temporary launcher terminal after Editor is alive (prevents empty workspace)
    if launcher_addr:
        cur_clients = clients_in_workspace(ws_id)
        launcher = next((c for c in cur_clients if c.get("address") == launcher_addr), None)
        if launcher and launcher.get("class") not in MANAGED_CLASSES:
            close_addr(launcher_addr)
            time.sleep(0.12)

    if not editor:
        log("Editor failed to spawn; aborting")
        return

    # 2. AI Assistant (top-right)
    if not ai:
        focus_addr(editor["address"])
        preselect("r")
        ai = spawn_managed(ws_id, CLS_AI)

    # 3. Regular Terminal (bottom-left-right)
    if not term:
        focus_addr(editor["address"])
        preselect("d")
        term = spawn_managed(ws_id, CLS_TERM)

    # 4. REPL (bottom-left-left) - delays love launch slightly so we can preselect below AI
    if not repl:
        anchor = term or editor
        focus_addr(anchor["address"])
        preselect("l" if term else "d")
        repl = spawn_managed(ws_id, CLS_REPL, delay_love=True)

    # 5. Preselect below AI so Love2D lands directly in the bottom-right corner
    if ai and not game:
        focus_addr(ai["address"])
        preselect("d")
        game = wait_for_client(
            ws_id, lambda c: find_game_client([c], game_title) is not None, timeout=8.0
        )

    time.sleep(0.15)
    repack_tree(ws_id, focus_editor=True)
    launch_watchdog(ws_id)
    log(f"start_workspace ws={ws_id} done")


def prepare_game_slot(ws_id: int) -> None:
    """Wait for a restarted Love2D window and repack it into the bottom-right corner."""
    game_title = parse_game_title()
    wait_for_client(
        ws_id, lambda c: find_game_client([c], game_title) is not None, timeout=8.0
    )
    time.sleep(0.15)
    repack_tree(ws_id, focus_editor=False)


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "layout"
    ws_id = (
        int(sys.argv[2])
        if len(sys.argv) > 2 and sys.argv[2]
        else hyprctl_json("activeworkspace")["id"]
    )
    launcher_addr = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] else None

    if mode == "start":
        start_workspace(ws_id, launcher_addr)
    elif mode == "layout":
        repack_tree(ws_id, focus_editor=False)
    elif mode == "prepare-game":
        prepare_game_slot(ws_id)
    elif mode == "watch":
        watch_workspace(ws_id)
    elif mode == "stop":
        stop_watchdog(ws_id)
    elif mode == "info":
        w, h = parse_game_resolution()
        print(f"workspace={ws_id} game_res={w}x{h} title={parse_game_title()}")
    else:
        print(
            f"Usage: {sys.argv[0]} [start|layout|prepare-game|watch|stop|info] [ws_id] [launcher_addr]",
            file=sys.stderr,
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
