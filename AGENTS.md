Based on the **Textual** docs (Context7: **`/textualize/textual`**) and your decisions (Linux-only, Python 3.11+, `uv`, Textual UI, git via CLI, strict read-only), here’s a clean starter **AGENTS.md** you can drop into the repo for a coding agent.

---

# AGENTS.md

## Project: Read-only TUI File Browser + Git Diff Preview (Textual)

### What this is

A lightweight, **read-only** terminal TUI app to supplement an AI coding workflow (e.g., Claude Code). It provides:

- **Left pane (~1/3)**
  1. **File tree browser** rooted at **current working directory (cwd)**, with collapsible folders.
  2. **Git changes list** (single flat list, lazygit-like), showing changed/staged files with concise status markers.

- **Right pane (~2/3)**
  - **Preview panel**:
    - For **unchanged files**: show raw file contents (read-only).
    - For **changed/staged files**: show `git diff` output by default with `+/-` and colors.

Navigation is keyboard-first:

- `Tab` cycles focus across panes (file tree → git list → preview).
- Arrow keys navigate selection/scroll.
- No mouse required.

### Non-goals (explicit)

- No editing files.
- No Git write operations (no add/commit/checkout/reset).
- No stash support.
- Not a replacement for lazygit; only status + diff + preview.

### Read-only guarantee (important)

This app must never modify:

- the filesystem
- the git index
- the working tree
- repository config

It may only execute read-only Git commands (e.g., `git status`, `git diff`, `git rev-parse`).

---

## Target platform

- **Linux only**
- Terminal: standard ANSI terminal, 256-color; truecolor when available
- Python: **3.11+**

---

## Stack / Tech choices

- **TUI framework:** [Textual](https://textual.textualize.io/)
  - Layout using Textual containers (`Horizontal`, `Vertical`, etc.)
  - File browser via Textual `Tree`
  - Git list via `ListView`
  - Preview via a scrollable, focusable widget (e.g., `RichLog`) to display long diffs/text
- **Git integration:** Git CLI via `subprocess` (no git-python dependency)
- **Packaging:** `uv` (project defined in `pyproject.toml`)
- Running Python commands via `uv run ****`, never plain python

---

## High-level architecture

### UI components

1. **FileTreePane**
   - Textual `Tree`
   - Shows all files/folders under cwd (optionally hide `.git/` to avoid noise/perf issues)

2. **GitStatusPane**
   - Textual `ListView`
   - Displays a single flat list of changed/staged files with status (derived from `git status --porcelain`)

3. **PreviewPane**
   - Scrollable preview area
   - Displays either:
     - raw file text, or
     - diff text from `git diff` / `git diff --cached` (default behavior mirrors lazygit: prefer unstaged diff when present)

### Data flow (intent)

- App start:
  - verify we are inside a git repo
  - load git status map
  - build file tree
- On selection change:
  - file tree selection updates preview (raw vs diff based on git status)
  - git list selection updates preview (diff always)
- On `r`:
  - refresh git status + update panes

### Performance / safety constraints

- Large files/diffs are **refused** (do not attempt to load/render):
  - show a message like “Preview disabled: file too large”
- Avoid blocking UI:
  - git diff calls should be cancellable / async where possible
  - if selection changes mid-diff, ignore stale results

---

## Git commands allowed (read-only)

Agents must only use these or equivalent read-only commands:

- `git rev-parse --is-inside-work-tree`
- `git status --porcelain=v1 -z`
- `git diff --color=always -- <path>` (unstaged)
- `git diff --cached --color=always -- <path>` (staged)

No other git commands unless explicitly approved.

---

## Repo layout (suggested)

- `src/<package_name>/app.py` — Textual App, layout, bindings
- `src/<package_name>/git.py` — status parsing, diff fetching (subprocess wrapper)
- `src/<package_name>/fs_tree.py` — tree building + path mapping
- `src/<package_name>/preview.py` — preview mode logic + size checks
- `tests/` — unit tests for git status parsing and preview routing

---

## Definition of Done (MVP)

- 3-pane UI with correct proportions
- Tab focus cycling works
- File tree expands/collapses and updates preview
- Git list shows changed/staged entries and updates preview
- Preview shows raw for unchanged, diff for changed/staged
- Large file/diff refusal implemented
- Verified no file write and no git-write operations exist in code

---

If you tell me the repository name/package name you want (e.g., `claude_tui`, `cc_tui`, etc.), I can tailor the file paths, entrypoint name, and a minimal `pyproject.toml` skeleton aligned with `uv` + Textual.
