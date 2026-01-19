import os
from typing import Optional, Set

from rich.text import Text
from textual.widgets import Tree
from textual.widgets.tree import TreeNode


def _get_status_color(x: str, y: str) -> str:
    if y == "A":
        return "green"
    if y == "D":
        return "red"
    if y == "M":
        return "yellow"
    if y == "?":
        return "cyan"
    if x == "A":
        return "green"
    if x == "D":
        return "red"
    if x == "M":
        return "yellow"
    return ""


def _render_entry_label(entry: str, x: str = " ", y: str = " ") -> Text:
    """Create a Tree label with optional git status prefix."""
    parts: list[Text] = []

    color = _get_status_color(x, y)
    status = f"{x}{y}"
    if color and status.strip():
        parts.append(Text(status + " ", style=color))

    parts.append(Text(entry))

    return Text.assemble(*parts)


def _clear_tree_root(tree: Tree) -> None:
    # Avoid removing children one-by-one via list indexing.
    for child in list(tree.root.children):
        child.remove()


def build_file_tree(
    tree: Tree,
    root_path: str,
    status_map: dict[str, tuple[str, str]],
    gitignored_paths: Set[str] | None = None,
) -> None:
    """Build only the first level; children are populated lazily on expand."""

    _clear_tree_root(tree)

    tree.root.label = Text("")
    tree.root.data = {"path": root_path, "is_dir": True, "loaded": True}
    tree.root.expand()

    _populate_dir_node(tree.root, root_path, root_path, status_map, gitignored_paths)



def _populate_dir_node(
    node: TreeNode,
    root_path: str,
    dir_path: str,
    status_map: dict[str, tuple[str, str]],
    gitignored_paths: Set[str] | None = None,
) -> None:
    if node.data is None:
        node.data = {}

    # Mark as loaded so we don't repopulate.
    node.data["loaded"] = True

    try:
        entries = os.listdir(dir_path)
    except (PermissionError, FileNotFoundError, NotADirectoryError, OSError):
        return

    # Keep UI stable: dirs first, then files, alpha.
    dirs: list[str] = []
    files: list[str] = []
    for entry in entries:
        if entry == ".git":
            continue
        full_path = os.path.join(dir_path, entry)
        try:
            is_dir = os.path.isdir(full_path)
        except PermissionError:
            continue

        if gitignored_paths is not None:
            rel_path = os.path.relpath(full_path, root_path).replace("\\", "/")

            # Match ignored directories even when git reports only their contents.
            # Git can report only ignored children (e.g. ".ruff_cache/CACHEDIR.TAG")
            # without also listing the parent directory (".ruff_cache/").
            rel_key = (rel_path.rstrip("/") + "/") if is_dir else rel_path
            if _is_gitignored(rel_key, gitignored_paths, root_path):
                continue

            if is_dir:
                # If any ignored path sits under this directory, hide the directory.
                dir_prefix = rel_key
                for ignored in gitignored_paths:
                    if ignored.startswith(dir_prefix):
                        rel_key = dir_prefix
                        break
                else:
                    dir_prefix = ""

                if dir_prefix:
                    continue

        (dirs if is_dir else files).append(entry)

    for entry in sorted(dirs) + sorted(files):
        full_path = os.path.join(dir_path, entry)
        is_dir = os.path.isdir(full_path)

        if is_dir:
            child = node.add(_render_entry_label(entry))
            child.data = {"path": full_path, "is_dir": True, "loaded": False}
            # Add a placeholder so the expand arrow shows; populated on expand.
            child.add_leaf(Text(""))
        else:
            rel_path = os.path.relpath(full_path, root_path).replace("\\", "/")
            x, y = status_map.get(rel_path, (" ", " "))
            child = node.add_leaf(_render_entry_label(entry, x=x, y=y))
            child.data = {"path": full_path, "is_dir": False}



def _build_ignored_prefixes(ignored: Set[str]) -> tuple[Set[str], Set[str]]:
    """Return (exact, prefixes) sets for fast ignore checks."""
    exact: Set[str] = set()
    prefixes: Set[str] = set()

    for entry in ignored:
        if not entry:
            continue
        entry = entry.replace("\\", "/")
        if entry.endswith("/"):
            prefixes.add(entry.rstrip("/"))
        else:
            exact.add(entry)

    return exact, prefixes


def _is_gitignored(rel_path: str, ignored: Set[str], root_path: str) -> bool:
    """Fast ignore check.

    `ignored` comes from `git status --ignored=matching -z`, so directories are
    already reported with a trailing slash. We treat those as prefix matches.

    `root_path` is kept for signature compatibility; it isn't used.
    """
    _ = root_path

    rel_path = rel_path.replace("\\", "/")
    if not ignored:
        return False

    if "__cache__" not in _is_gitignored.__dict__:
        _is_gitignored.__cache__ = {}  # type: ignore[attr-defined]

    cache = _is_gitignored.__cache__  # type: ignore[attr-defined]
    cached = cache.get(id(ignored))
    if cached is None:
        cached = _build_ignored_prefixes(ignored)
        cache[id(ignored)] = cached

    exact, prefixes = cached

    if rel_path in exact:
        return True

    # Check prefixes by walking up parents (O(depth), not O(N_ignored)).
    parent = rel_path
    while True:
        parent = parent.rsplit("/", 1)[0] if "/" in parent else ""
        if not parent:
            return False
        if parent in prefixes:
            return True


def get_node_path(node: TreeNode) -> Optional[str]:
    if node.data:
        return node.data.get("path")
    return None


def get_node_is_dir(node: TreeNode) -> bool:
    if node.data:
        return node.data.get("is_dir", False)
    return False


def get_node_loaded(node: TreeNode) -> bool:
    if node.data:
        return node.data.get("loaded", True)
    return True


def populate_node_children(
    node: TreeNode,
    root_path: str,
    status_map: dict[str, tuple[str, str]],
    gitignored_paths: Set[str] | None = None,
) -> None:
    """Populate a directory TreeNode if it hasn't been loaded yet."""
    if not get_node_is_dir(node):
        return
    if get_node_loaded(node):
        return

    # Clear placeholder(s)
    for child in list(node.children):
        child.remove()

    path = get_node_path(node)
    if not path:
        return

    _populate_dir_node(node, root_path, path, status_map, gitignored_paths)
