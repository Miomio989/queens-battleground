#!/usr/bin/env python3
"""Queen's Battleground — Portable Launcher (double-click qb.py on Windows 10 or run with python qb.py)."""
import os
import sys

# Ensure 100% portable path resolution regardless of working directory
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)


def _show_error(title, msg):
    sys.stderr.write(f"[{title}] {msg}\n")
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, msg, title, 0x10)
        except Exception:
            pass


def main():
    try:
        import pygame  # noqa: F401
    except ImportError:
        _show_error(
            "Queen's Battleground — Missing PyGame",
            "PyGame is required to launch Queen's Battleground.\n\n"
            "Install it with:\n    pip install pygame\n\n"
            "Then double-click qb.py again.",
        )
        sys.exit(1)

    force_res = None
    force_backend = None
    force_mute = False
    for arg in sys.argv[1:]:
        a = arg.lower()
        if a in ("--480p", "-480"):
            force_res = "480p"
        elif a in ("--720p", "-720"):
            force_res = "720p"
        elif a in ("--software", "--sw"):
            force_backend = "sw"
        elif a in ("--opengl", "--gl"):
            force_backend = "gl"
        elif a in ("--mute", "-m"):
            force_mute = True

    try:
        from engine.game import QueensBattlegroundApp
        app = QueensBattlegroundApp(
            force_res=force_res,
            force_backend=force_backend,
            force_mute=force_mute,
        )
        app.run()
    except Exception as exc:
        import traceback
        _show_error("Queen's Battleground — Runtime Error", f"{exc}\n\n{traceback.format_exc()}")
        sys.exit(1)


if __name__ == "__main__":
    main()
