import os
from typing import Optional

from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Tree, ListView, ListItem, Label, RichLog
from textual.reactive import var
from textual import work

from rich.syntax import Syntax
from rich.text import Text

from .git import (
    is_inside_git_repo,
    parse_git_status,
    get_git_items_from_status,
    get_ignored_paths,
)
from .fs_tree import (
    build_file_tree,
    get_node_path,
    get_node_is_dir,
    populate_node_children,
)
from .preview import (
    PreviewContent,
    render_preview,
    render_directory_message,
    render_loading_message,
)


class GitListItem(ListItem):
    def __init__(self, path: str, status: str, **kwargs):
        super().__init__(**kwargs)
        self.path = path
        self.status = status
        self._determine_label()

    def _get_status_color(self) -> str:
        x, y = self.status[0], self.status[1] if len(self.status) > 1 else " "
        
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

    def _determine_label(self) -> None:
        color = self._get_status_color()
        if color:
            self.label_text = f'[{color}]{self.status}[/] {self.path}'
        else:
            self.label_text = f'{self.status} {self.path}'

    def compose(self) -> ComposeResult:
        yield Label(self.label_text)


class FileTreePane(Tree):
    def on_tree_node_highlighted(self, event: Tree.NodeHighlighted) -> None:
        if isinstance(self.app, PortholeApp):
            self.app.on_tree_node_selected(event.node)

    def on_tree_node_expanded(self, event: Tree.NodeExpanded) -> None:
        if isinstance(self.app, PortholeApp):
            self.app.on_tree_node_expanded(event)


class GitStatusPane(ListView):
    def on_list_view_highlighted(self, event: ListView.Highlighted) -> None:
        if isinstance(self.app, PortholeApp):
            self.app.on_git_list_selected(event.item)


class PreviewPane(RichLog):
    def __init__(self, *args, **kwargs):
        # RichLog doesn't word-wrap by default; enable it so previews don't
        # require horizontal scrolling.
        kwargs.setdefault("wrap", True)
        super().__init__(*args, **kwargs)

    def set_content(self, content: PreviewContent) -> None:
        self.clear()
        if content.is_ansi:
            self.write(Text.from_ansi(str(content.content)))
        elif getattr(content, "is_rich", False) and isinstance(content.content, Syntax):
            self.write(content.content)
        else:
            self.write(content.content)


class PortholeApp(App):
    CSS = """
    Label#header {
        height: 1;
        dock: top;
        padding: 0 1;
        background: $panel;
        color: $text;
    }
    Horizontal {
        height: 100%;
        width: 100%;
    }
    Vertical {
        height: 100%;
    }
    Vertical#left {
        width: 33%;
    }
    Vertical#right {
        width: 67%;
    }
    FileTreePane {
        height: 50%;
        border: solid $primary;
        padding: 0;
    }
    GitStatusPane {
        height: 50%;
        border: solid $primary;
        padding: 0;
    }
    PreviewPane {
        height: 100%;
        border: solid $primary;
        padding: 1;
        overflow-y: auto;
        overflow-x: hidden;
    }
    PreviewPane:focus {
        border: double $accent;
    }
    FileTreePane:focus {
        border: double $accent;
    }
    GitStatusPane:focus {
        border: double $accent;
    }
    Label#footer {
        height: 1;
        dock: bottom;
        padding: 0 1;
        background: $panel;
        color: $text;
    }
    """

    BINDINGS = [
        ("q", "quit", "Quit"),
        ("r", "refresh", "Refresh"),
        ("h", "toggle_gitignore", "Hide Ignored"),
        ("H", "toggle_gitignore", "Hide Ignored"),
        ("tab", "focus_next", "Next Pane"),
        ("shift+tab", "focus_previous", "Prev Pane"),
    ]

    cwd = var[str](lambda: os.getcwd())
    hide_gitignored = var[bool](False)

    def __init__(self):
        super().__init__()
        self.status_map: dict[str, tuple[str, str]] = {}
        self.current_preview_path: Optional[str] = None
        self.gitignored_paths: set[str] = set()
        self._changes_count: int = 0
        self._preview_worker = None

    def on_mount(self) -> None:
        if not is_inside_git_repo(self.cwd):
            self.exit(message="Not a git repository. Exiting.")
            return

        # Set border titles
        self.query_one("#file_tree", FileTreePane).border_title = "Files"
        self.query_one("#git_status", GitStatusPane).border_title = "Changes"
        self.query_one("#preview", PreviewPane).border_title = "Preview"

        self.refresh_data()
        self.update_chrome()

    def compose(self) -> ComposeResult:
        yield Label("", id="header")
        with Horizontal():
            with Vertical(id="left"):
                yield FileTreePane("Files", id="file_tree")
                yield GitStatusPane(id="git_status")
            with Vertical(id="right"):
                yield PreviewPane(id="preview")
        yield Label("", id="footer")

    def refresh_data(self) -> None:
        self.status_map = parse_git_status(self.cwd)
        if self.hide_gitignored:
            self.gitignored_paths = get_ignored_paths(self.cwd)
        else:
            # Avoid the expensive ignored scan unless it's needed.
            self.gitignored_paths = set()
        self._changes_count = len(self.status_map)

        file_tree = self.query_one("#file_tree", FileTreePane)
        ignored = self.gitignored_paths if self.hide_gitignored else None
        build_file_tree(file_tree, self.cwd, self.status_map, ignored)

        git_list = self.query_one("#git_status", GitStatusPane)
        git_list.clear()
        items = get_git_items_from_status(self.status_map)
        for item in items:
            git_list.append(
                GitListItem(
                    item['path'],
                    f"{item['x']}{item['y']}"
                )
            )

        self.query_one("#preview", PreviewPane).write(
            "Press 'r' to refresh. Use Tab to navigate panes."
        )

        self.update_chrome()

    def action_refresh(self) -> None:
        self.refresh_data()

    def on_tree_node_selected(self, event_or_node) -> None:
        # Handle both TreeNode (direct call) and Tree.NodeSelected (event)
        from textual.widgets.tree import TreeNode
        if isinstance(event_or_node, TreeNode):
            node = event_or_node
        elif hasattr(event_or_node, 'node'):
            node = event_or_node.node
        else:
            return

        path = get_node_path(node)
        if not path:
            return

        if get_node_is_dir(node):
            self.update_preview(render_directory_message(path))
            return

        self.current_preview_path = path
        self._schedule_preview(path, force_diff=False)

    def on_tree_node_expanded(self, event_or_node) -> None:
        from textual.widgets.tree import TreeNode

        node = event_or_node.node if hasattr(event_or_node, "node") else event_or_node
        if not isinstance(node, TreeNode):
            return

        populate_node_children(
            node,
            self.cwd,
            self.status_map,
            self.gitignored_paths if self.hide_gitignored else None,
        )

    def on_git_list_selected(self, item: Optional[ListItem]) -> None:
        if item is None:
            return

        if not isinstance(item, GitListItem):
            return

        path = item.path
        full_path = os.path.join(self.cwd, path)
        self.current_preview_path = full_path
        self._schedule_preview(full_path, force_diff=True)

    @work(exclusive=True)
    async def _load_preview_worker(self, path: str, force_diff: bool) -> None:
        result = await render_preview(
            self.cwd, path, self.status_map, force_diff=force_diff
        )
        if self.current_preview_path == path:
            self.update_preview(result)

    def _schedule_preview(self, path: str, force_diff: bool) -> None:
        # Cancel only the previous preview worker to avoid global churn.
        if hasattr(self, "_preview_worker") and self._preview_worker is not None:
            try:
                self._preview_worker.cancel()
            except Exception:
                pass

        preview = self.query_one("#preview", PreviewPane)
        preview.set_content(render_loading_message())

        self._preview_worker = self._load_preview_worker(path, force_diff)

    def update_preview(self, content: PreviewContent) -> None:
        self.query_one("#preview", PreviewPane).set_content(content)

        # Update preview subtitle with current file, if any
        preview = self.query_one("#preview", PreviewPane)
        if self.current_preview_path:
            try:
                rel = os.path.relpath(self.current_preview_path, self.cwd)
            except Exception:
                rel = self.current_preview_path
            preview.border_subtitle = rel
        else:
            preview.border_subtitle = ""

        self.update_chrome()

    def update_chrome(self) -> None:
        hide_label = "HIDE" if self.hide_gitignored else "SHOW"
        hide_color = "black on green" if self.hide_gitignored else "black on grey30"
        hide_pill = f"[{hide_color}] {hide_label} IGNORED [/]"

        repo_name = os.path.basename(self.cwd.rstrip(os.sep)) or self.cwd
        ignored_count = len(self.gitignored_paths) if self.hide_gitignored else 0
        header_text = (
            f"[bold]Porthole[/]  [dim]{repo_name}[/]  "
            f"changes: [yellow]{self._changes_count}[/]  "
            f"ignored: [cyan]{ignored_count}[/]  "
            f"{hide_pill}"
        )
        self.query_one("#header", Label).update(header_text)

        footer_text = (
            f"[bold]q[/] quit  [bold]r[/] refresh  [bold]h[/] toggle  "
            f"{hide_pill}  [bold]tab[/] cycle"
        )
        self.query_one("#footer", Label).update(footer_text)

        file_tree = self.query_one("#file_tree", FileTreePane)
        file_tree.border_subtitle = "ignored hidden" if self.hide_gitignored else "ignored shown"

        git_status = self.query_one("#git_status", GitStatusPane)
        git_status.border_subtitle = f"{self._changes_count} items"

    def action_toggle_gitignore(self) -> None:
        self.hide_gitignored = not self.hide_gitignored
        self.refresh_data()


def main():
    app = PortholeApp()
    app.run()


if __name__ == "__main__":
    main()
