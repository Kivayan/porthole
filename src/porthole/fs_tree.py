import os
from typing import Optional, Set
from textual.widgets import Tree
from textual.widgets.tree import TreeNode


def _get_status_color(x: str, y: str) -> str:
    if y == "A":
        return "green"
    elif y == "D":
        return "red"
    elif y == "M":
        return "yellow"
    elif y == "?":
        return "cyan"
    elif x == "A":
        return "green"
    elif x == "D":
        return "red"
    elif x == "M":
        return "yellow"
    else:
        return ""


def build_file_tree(
    tree: Tree, root_path: str, status_map: dict[str, tuple[str, str]],
    gitignored_paths: Set[str] | None = None
) -> None:
    while len(tree.root.children) > 0:
        tree.root.children[0].remove()

    tree.root.label = ""
    tree.root.data = {"path": root_path, "is_dir": True}
    tree.root.expand()

    try:
        entries = sorted(os.listdir(root_path))
    except PermissionError:
        return

    for entry in entries:
        if entry == ".git":
            continue

        full_path = os.path.join(root_path, entry)
        try:
            is_dir = os.path.isdir(full_path)
        except PermissionError:
            continue

        if gitignored_paths is not None:
            rel_path = os.path.relpath(full_path, root_path).replace("\\", "/")
            if _is_gitignored(rel_path, gitignored_paths, root_path):
                continue

        if is_dir:
            node = tree.root.add(f"📁 {entry}")
            node.data = {"path": full_path, "is_dir": True}
            _add_directory(node, root_path, full_path, status_map, gitignored_paths)
        else:
            rel_path = os.path.relpath(full_path, root_path).replace("\\", "/")
            x, y = status_map.get(rel_path, (" ", " "))
            color = _get_status_color(x, y)
            status_text = f"{x}{y}" if color else ""
            if status_text:
                label = f"[{color}]{status_text}[/] 📄 {entry}"
            else:
                label = f"📄 {entry}"
            node = tree.root.add_leaf(label)
            node.data = {"path": full_path, "is_dir": False}


def _add_directory(
    node: TreeNode,
    root_path: str,
    dir_path: str,
    status_map: dict[str, tuple[str, str]],
    gitignored_paths: Set[str] | None = None,
) -> None:
    try:
        entries = sorted(os.listdir(dir_path))
    except PermissionError:
        return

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
            if _is_gitignored(rel_path, gitignored_paths, root_path):
                continue

        if is_dir:
            child = node.add(f"📁 {entry}")
            child.data = {"path": full_path, "is_dir": True}
            _add_directory(child, root_path, full_path, status_map, gitignored_paths)
        else:
            rel_path = os.path.relpath(full_path, root_path).replace("\\", "/")
            x, y = status_map.get(rel_path, (" ", " "))
            color = _get_status_color(x, y)
            status_text = f"{x}{y}" if color else ""
            if status_text:
                label = f"[{color}]{status_text}[/] 📄 {entry}"
            else:
                label = f"📄 {entry}"
            child = node.add_leaf(label)
            child.data = {"path": full_path, "is_dir": False}


def _is_gitignored(rel_path: str, ignored: Set[str], root_path: str) -> bool:
    """Check if a relative path should be considered ignored.

    `ignored` is a set of git-reported ignored paths (relative to repo root).
    If an ignored entry is a directory, treat it as a prefix match.
    """
    rel_path = rel_path.replace("\\", "/")
    if rel_path in ignored:
        return True

    # Git may report ignored directories with a trailing slash.
    for entry in ignored:
        if not entry:
            continue
        normalized = entry.rstrip("/")
        if not normalized:
            continue

        # If the ignored entry is a directory on disk, treat as prefix.
        if entry.endswith("/") or os.path.isdir(os.path.join(root_path, normalized)):
            if rel_path == normalized or rel_path.startswith(normalized + "/"):
                return True

    return False


def get_node_path(node: TreeNode) -> Optional[str]:
    if node.data:
        return node.data.get("path")
    return None


def get_node_is_dir(node: TreeNode) -> bool:
    if node.data:
        return node.data.get("is_dir", False)
    return False
