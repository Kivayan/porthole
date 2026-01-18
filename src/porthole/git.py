import asyncio
import os
import subprocess
from typing import Optional, Tuple, Set
import fnmatch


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
    status_map = {}
    success, output = run_git_command(cwd, "status", "--porcelain=v1")

    if not success:
        return status_map

    for line in output.split("\n"):
        if not line:
            continue

        x = line[0] if len(line) > 0 else " "
        y = line[1] if len(line) > 1 else " "
        path = line[3:] if len(line) > 3 else ""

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


def get_git_items(cwd: str) -> list[dict]:
    status_map = parse_git_status(cwd)
    items = []

    for path, (x, y) in sorted(status_map.items()):
        # Skip directories, only show individual files
        full_path = os.path.join(cwd, path)
        if os.path.isdir(full_path):
            continue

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

        ignored.add(path.replace("\\", "/"))

    return ignored


def _parse_gitignore_line(line: str) -> Optional[str]:
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    if line.startswith("!"):
        return None
    if line.startswith("\\"):
        line = line[1:]
    return line


def _load_gitignore_patterns(path: str) -> Set[str]:
    patterns = set()
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                pattern = _parse_gitignore_line(line)
                if pattern:
                    patterns.add(pattern)
    except (FileNotFoundError, PermissionError, OSError):
        pass
    return patterns


def get_gitignore_patterns(cwd: str) -> Set[str]:
    patterns = set()
    current = cwd

    while True:
        gitignore_path = os.path.join(current, ".gitignore")
        patterns.update(_load_gitignore_patterns(gitignore_path))

        parent = os.path.dirname(current)
        if parent == current:
            break
        current = parent

    return patterns


def is_gitignored(path: str, patterns: Set[str], base_path: str) -> bool:
    rel_path = os.path.relpath(path, base_path)
    path_parts = rel_path.replace("\\", "/").split("/")

    for pattern in patterns:
        pattern_normalized = pattern.rstrip("/")
        if "/" in pattern_normalized:
            pattern_parts = pattern_normalized.split("/")
            if pattern_parts[0] == "":
                if _match_path(pattern_parts[1:], path_parts):
                    return True
            else:
                if _match_path(pattern_parts, path_parts):
                    return True
        else:
            for i in range(len(path_parts)):
                if fnmatch.fnmatch(path_parts[i], pattern_normalized):
                    return True

    return False


def _match_path(pattern_parts: list[str], path_parts: list[str]) -> bool:
    pattern_idx = 0
    path_idx = 0

    while pattern_idx < len(pattern_parts) and path_idx < len(path_parts):
        pattern = pattern_parts[pattern_idx]
        path_part = path_parts[path_idx]

        if pattern == "**":
            if pattern_idx == len(pattern_parts) - 1:
                return True
            pattern_idx += 1
            if pattern_idx >= len(pattern_parts):
                return True
            for i in range(path_idx, len(path_parts)):
                if _match_path(pattern_parts[pattern_idx:], path_parts[i:]):
                    return True
            return False
        elif fnmatch.fnmatch(path_part, pattern):
            pattern_idx += 1
            path_idx += 1
        else:
            return False

    return pattern_idx >= len(pattern_parts) and path_idx >= len(path_parts)
