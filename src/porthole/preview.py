import os
from collections import OrderedDict
from typing import Tuple

from rich.syntax import Syntax

from .git import (
    MAX_DIFF_BYTES,
    MAX_FILE_BYTES,
    get_diff,
    get_file_size,
)


_CACHE_MAX_ITEMS = 64


class _PreviewCache:
    def __init__(self, max_items: int = _CACHE_MAX_ITEMS):
        self.max_items = max_items
        self._items: "OrderedDict[tuple, PreviewContent]" = OrderedDict()

    def get(self, key: tuple) -> "PreviewContent | None":
        value = self._items.get(key)
        if value is None:
            return None
        self._items.move_to_end(key)
        return value

    def put(self, key: tuple, value: "PreviewContent") -> None:
        self._items[key] = value
        self._items.move_to_end(key)
        while len(self._items) > self.max_items:
            self._items.popitem(last=False)


_preview_cache = _PreviewCache()


class PreviewContent:
    def __init__(
        self,
        content: object,
        is_ansi: bool = False,
        error: bool = False,
        is_rich: bool = False,
    ):
        self.content = content
        self.is_ansi = is_ansi
        self.error = error
        self.is_rich = is_rich


def check_file_size(path: str) -> Tuple[bool, str]:
    size = get_file_size(path)
    if size > MAX_FILE_BYTES:
        size_mb = size / 1_000_000
        limit_mb = MAX_FILE_BYTES / 1_000_000
        return False, f"Preview disabled: file is {size_mb:.1f}MB (limit {limit_mb}MB)"
    return True, ""


def check_diff_size(diff_output: str) -> Tuple[bool, str]:
    size = len(diff_output.encode("utf-8"))
    if size > MAX_DIFF_BYTES:
        size_mb = size / 1_000_000
        limit_mb = MAX_DIFF_BYTES / 1_000_000
        return False, f"Preview disabled: diff is {size_mb:.1f}MB (limit {limit_mb}MB)"
    return True, ""


def read_file_content(path: str) -> str:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    except Exception:
        return "Error: Could not read file"


def render_syntax_highlight(path: str, code: str) -> "Syntax | None":
    ext = os.path.splitext(path)[1].lstrip(".").lower()
    if not ext:
        return None

    try:
        return Syntax(code, ext, theme="monokai", line_numbers=False, word_wrap=True)
    except Exception:
        return None


async def render_preview(
    cwd: str,
    path: str,
    status_map: dict[str, tuple[str, str]],
    force_diff: bool = False,
) -> PreviewContent:
    rel_path = os.path.relpath(path, cwd).replace("\\", "/")

    if os.path.isdir(path):
        return PreviewContent(f"Directory: {path}")

    x, y = status_map.get(rel_path, (" ", " "))
    is_changed = x != " " or y != " "

    # Untracked files (??) show raw content, not diff
    is_untracked = x == "?" and y == "?"

    diff_mode: str | None = None
    cached = False
    if (force_diff and not is_untracked) or (is_changed and not is_untracked):
        if y != " " and y != "?":
            diff_mode = "unstaged"
            cached = False
        elif x != " " and x != "?":
            diff_mode = "staged"
            cached = True
        else:
            diff_mode = "none"

    cache_key = (rel_path, diff_mode, f"{x}{y}")
    cached_value = _preview_cache.get(cache_key)
    if cached_value is not None:
        return cached_value

    if diff_mode and diff_mode != "none":
        success, output = await get_diff(cwd, rel_path, cached=cached)
        if not success:
            result = PreviewContent(f"Error: {output}", error=True)
            _preview_cache.put(cache_key, result)
            return result

        ok, error_msg = check_diff_size(output)
        if not ok and error_msg:
            result = PreviewContent(error_msg, error=True)
            _preview_cache.put(cache_key, result)
            return result

        result = PreviewContent(output, is_ansi=True)
        _preview_cache.put(cache_key, result)
        return result

    ok, error_msg = check_file_size(path)
    if not ok and error_msg:
        result = PreviewContent(error_msg, error=True)
        _preview_cache.put(cache_key, result)
        return result

    content = read_file_content(path)
    syntax = render_syntax_highlight(path, content)
    if syntax is not None:
        result = PreviewContent(syntax, is_ansi=False, is_rich=True)
    else:
        result = PreviewContent(content, is_ansi=False)

    _preview_cache.put(cache_key, result)
    return result


def render_directory_message(path: str) -> PreviewContent:
    return PreviewContent(f"Directory: {path}")


def render_loading_message() -> PreviewContent:
    return PreviewContent("Loading diff...", error=False)


def render_error(message: str) -> PreviewContent:
    return PreviewContent(f"Error: {message}", error=True)
