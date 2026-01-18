# Porthole

A read-only TUI file browser with git diff preview for Linux terminals.

## Features

- **File Tree**: Browse all files and directories in current working directory
- **Git Status**: View changed and staged files with status markers
- **Color Coding**: Universally recognizable file status colors:
  - 🟢 **Green** - Added files
  - 🟡 **Yellow** - Modified files
  - 🔴 **Red** - Deleted files
  - 🔵 **Cyan** - Untracked files
- **Preview Pane**:
  - Show raw content for unchanged and untracked files
  - Show git diff (with colors) for changed/staged files
  - Large file/diff refusal (2MB limit)
  - **Word wrap** - No horizontal scrolling, text wraps to fit
- **UI**: Borders with titles for each pane (Files, Changes, Preview)
- **Keyboard Navigation**: Tab to cycle focus between panes, arrow keys to navigate
- **Keyboard Shortcuts Reference** (displayed at bottom): q, r, tab, shift+tab

## Requirements

- Linux
- Python 3.11+
- Git repository

## Installation

```bash
uv sync
```

## Usage

```bash
uv run porthole
```

Or after installation:

```bash
porthole
```

## Key Bindings

- `q` - Quit
- `r` - Refresh filesystem and git status
- `Tab` - Cycle focus between panes
- `Shift+Tab` - Reverse focus cycle
- Arrow keys - Navigate within focused pane
- `Enter` - Expand/collapse directory in file tree

## Read-Only Guarantee

This app never modifies:

- The filesystem
- The git index
- The working tree
- Repository configuration

Only read-only git commands are used (`status`, `diff`, `rev-parse`).

## License

MIT
