import asyncio
import os
import subprocess
from typing import Tuple, Set


MAX_FILE_BYTES = 2_000_000
MAX_DIFF_BYTES = 2_000_000


def run_git_command(
    cwd: str, *args: str, timeout: int = 30
) -> Tuple[bool, str]:
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return True, result.stdout
    except subprocess.TimeoutExpired:
        return False, "Git command timed out"
    except FileNotFoundError:
        return False, "Git not found"
    except Exception as e:
        return False, str(e)


def is_inside_git_repo(cwd: str) -> bool:
    success, output = run_git_command(cwd, "rev-parse", "--is-inside-work-tree")
    return success and output.strip() == "true"


def parse_git_status(cwd: str) -> dict[str, Tuple[str, str]]:
    """Parse `git status --porcelain=v1 -z` into a map.

    Keys are normalized to use `/`.
    """

    status_map: dict[str, Tuple[str, str]] = {}
    success, output = run_git_command(cwd, "status", "--porcelain=v1", "-z")

    if not success or not output:
        return status_map

    for record in output.split("\0"):
        if not record:
            continue
        if len(record) < 3:
            continue

        x = record[0]
        y = record[1]
        payload = record[3:]
        if not payload:
            continue

        # Renames copy format is: "old -> new".
        if " -> " in payload:
            payload = payload.split(" -> ")[-1]

        path = payload.strip().replace("\\", "/")
        if path:
            status_map[path] = (x, y)

    return status_map


async def get_diff(
    cwd: str, path: str, cached: bool = False
) -> Tuple[bool, str]:
    args = ["diff", "--color=always", "--", path]
    if cached:
        args.insert(1, "--cached")

    return await asyncio.to_thread(run_git_command, cwd, *args, timeout=60)


def get_file_size(path: str) -> int:
    try:
        return os.stat(path).st_size
    except OSError:
        return 0


def get_git_items_from_status(status_map: dict[str, Tuple[str, str]]) -> list[dict]:
    items: list[dict] = []

    for path, (x, y) in sorted(status_map.items()):
        # Git porcelain reports paths; treating them as files is sufficient.
        items.append({"path": path, "x": x, "y": y})

    return items


def get_ignored_paths(cwd: str) -> Set[str]:
    """Return ignored paths reported by git (relative to repo root).

    Uses read-only porcelain output. Paths are returned normalized with `/`.
    """
    ignored: Set[str] = set()
    success, output = run_git_command(
        cwd,
        "status",
        "--porcelain=v1",
        "--ignored=matching",
        "-z",
    )
    if not success or not output:
        return ignored

    # With -z, entries are NUL-separated and take the form: "XY <path>\0".
    for record in output.split("\0"):
        if not record:
            continue
        if len(record) < 3:
            continue
        x = record[0]
        y = record[1]
        if x != "!" or y != "!":
            continue

        path = record[3:] if len(record) > 3 else ""
        path = path.strip()
        if not path:
            continue

        path = path.replace("\\", "/")

        # `git status --ignored=matching` reports ignored directories without
        # a trailing slash. Normalize to "dir/" so the UI can treat ignored
        # directories as prefix matches.
        if path and not path.endswith("/"):
            abs_path = os.path.join(cwd, path)
            try:
                if os.path.isdir(abs_path):
                    path = path + "/"
            except OSError:
                pass

        ignored.add(path)

    return ignored
