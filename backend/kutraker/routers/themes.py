from __future__ import annotations

import json
import os
import re
import stat
import unicodedata

from fastapi import APIRouter, Request

router = APIRouter(prefix="/api/v1", tags=["themes"])

ALLOWED_VARIABLES = frozenset({
    "--app-bg", "--app-surface", "--app-surface-raised", "--app-border",
    "--app-text", "--app-muted", "--app-accent", "--app-accent-hover",
})
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.json", re.ASCII)
_COLOR = re.compile(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})", re.ASCII)
_MAX_THEME_BYTES = 16 * 1024


def _unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def valid_variables(variables: object) -> bool:
    return (isinstance(variables, dict) and bool(variables)
            and all(key in ALLOWED_VARIABLES and isinstance(value, str)
                    and _COLOR.fullmatch(value) for key, value in variables.items()))


def _read_theme(directory_fd: int, filename: str) -> dict | None:
    try:
        info = os.stat(filename, dir_fd=directory_fd, follow_symlinks=False)
        if not stat.S_ISREG(info.st_mode) or info.st_size > _MAX_THEME_BYTES:
            return None
        fd = os.open(filename, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory_fd)
        with os.fdopen(fd, "rb") as file:
            if not stat.S_ISREG(os.fstat(file.fileno()).st_mode):
                return None
            data = file.read(_MAX_THEME_BYTES + 1)
        if len(data) > _MAX_THEME_BYTES:
            return None
        theme = json.loads(data.decode("utf-8"), object_pairs_hook=_unique_object)
        if not isinstance(theme, dict) or set(theme) != {"name", "variables"}:
            return None
        name, variables = theme["name"], theme["variables"]
        if (not isinstance(name, str) or not name.strip() or len(name) > 80
                or any(unicodedata.category(char) in {"Cc", "Cs"} for char in name)):
            return None
        if not valid_variables(variables):
            return None
        return {"id": filename[:-5], "name": name, "variables": variables}
    except (OSError, UnicodeError, ValueError, RecursionError):
        return None


def _list_themes(path: str) -> list[dict]:
    try:
        directory_fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError:
        return []
    try:
        themes = []
        for filename in sorted(os.listdir(directory_fd)):
            if _ID.fullmatch(filename):
                theme = _read_theme(directory_fd, filename)
                if theme is not None:
                    themes.append(theme)
        return themes
    except OSError:
        return []
    finally:
        os.close(directory_fd)


@router.get("/themes")
def list_themes(request: Request) -> list[dict]:
    return _list_themes(request.app.state.settings.themes_dir)
