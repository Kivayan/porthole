import os
from typing import Optional, Tuple

from .git import (
    MAX_DIFF_BYTES,
    MAX_FILE_BYTES,
    get_diff,
    get_file_size,
)


class PreviewContent:
    def __init__(
        self,
        content: str,
        is_ansi: bool = False,
        error: bool = False,
    ):
        self.content = content
        self.is_ansi = is_ansi
        self.error = error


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
        return f"Error: Could not read file"


async def render_preview(
    cwd: str,
    path: str,
    status_map: dict[str, tuple[str, str]],
    force_diff: bool = False,
) -> PreviewContent:
    rel_path = os.path.relpath(path, cwd)

    if os.path.isdir(path):
        return PreviewContent(f"Directory: {path}")

    x, y = status_map.get(rel_path, (" ", " "))
    is_changed = x != " " or y != " "

    # Untracked files (??) show raw content, not diff
    is_untracked = x == "?" and y == "?"

    if (force_diff and not is_untracked) or (is_changed and not is_untracked):
        if y != " " and y != "?":
            success, output = await get_diff(cwd, rel_path, cached=False)
        elif x != " " and x != "?":
            success, output = await get_diff(cwd, rel_path, cached=True)
        else:
            success, output = False, "No changes to show"

        if not success:
            return PreviewContent(f"Error: {output}", error=True)

        ok, error_msg = check_diff_size(output)
        if not ok and error_msg:
            return PreviewContent(error_msg, error=True)

        return PreviewContent(output, is_ansi=True)
    else:
        ok, error_msg = check_file_size(path)
        if not ok and error_msg:
            return PreviewContent(error_msg, error=True)

        content = read_file_content(path)
        return PreviewContent(content, is_ansi=False)


def render_directory_message(path: str) -> PreviewContent:
    return PreviewContent(f"Directory: {path}")


def render_loading_message() -> PreviewContent:
    return PreviewContent("Loading diff...", error=False)


def render_error(message: str) -> PreviewContent:
    return PreviewContent(f"Error: {message}", error=True)
