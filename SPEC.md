Based on the official **Textual** documentation (Context7 library **`/textualize/textual`**) for **layout containers (Horizontal/Vertical/ScrollableContainer)**, **Tree widget construction**, **ListView events**, **key bindings & focus with Tab/Shift+Tab**, and **RichLog as a focusable scrollable output widget**, here is a handoff-ready, _read-only_ spec for your app.

---

# Spec: Read-only TUI “Claude Workflow Browser” (Linux, Python 3.11+, Textual)

## 0) One-line summary (scope)

A **Linux-only, read-only** terminal TUI built with **Textual** that shows:

- a **file tree** (collapsible),
- a **Git changed/staged list** (single list, lazygit-like),
- a **preview pane** that shows **raw content for unchanged files** and **diff for changed/staged files by default**.

No editing, no git writes, no stash support.

---

## 1) Hard requirements (must)

### 1.1 Read-only guarantee

- The app **must not modify** repository state or working tree.
- Only “read” git commands are allowed (e.g., `status`, `diff`, `rev-parse`).
- No `git add`, `git checkout`, `git reset`, `git commit`, etc.
- No file writes of any kind.

### 1.2 Repo assumption

- **Runs inside a Git repo** (your “A” choice).
- Root for file browser is **current working directory (`cwd`)**.
- If `cwd` is not inside a git worktree:
  - app shows a clear error (“Not a git repository”) and exits with non‑zero code **or** starts with Git panel disabled (pick one; recommended: **exit**, since you said “single repo”).

### 1.3 Show everything in file browser

- File tree shows **all files/folders**, including dotfiles.
- Only exception: optionally hide `.git/` to avoid huge/noisy trees (recommend hiding `.git/` even though “show everything”; otherwise UX suffers).

### 1.4 Large file policy (refuse)

- If a file is “too large”, preview must **refuse** and show a message.
- Default thresholds (configurable constants):
  - `MAX_FILE_BYTES = 2_000_000` (2 MB)
  - `MAX_DIFF_BYTES = 2_000_000` (or `MAX_DIFF_LINES = 20_000`)
- Message example: `Preview disabled: file is 8.7MB (limit 2MB).`

---

## 2) UI layout (3 panes)

Textual layout per docs: use **Horizontal** container + **Vertical** containers (Textual supports these layout primitives).

### 2.1 Columns

- Main screen split into:
  - **Left column ~1/3** width
  - **Right column ~2/3** width

### 2.2 Panes

**Left column (Vertical split)**

1. **File Tree Pane** (top-left)
   - Collapsible folder tree
   - Shows cwd as root node
2. **Git Pane** (bottom-left)
   - Single list of changed/staged items (no section grouping)

**Right column** 3. **Preview Pane**

- Scrollable, focusable
- Shows raw file content or diff (see rules)

### 2.3 Focus model (Tab navigation)

Per Textual docs, focusable widgets participate in Tab focus. Implement:

- `Tab`: cycle focus **FileTree → GitList → Preview → ...**
- `Shift+Tab`: reverse cycle (Textual default)
- Focus styling: visually highlight focused pane border via CSS (`:focus` styling is supported in Textual docs).

---

## 3) Widgets (Textual)

Use Textual widgets consistent with docs:

- **File Tree**: `Tree`
  - Build using `tree.root.add(...)` and `add_leaf(...)` (per Tree docs)
  - Supports expand/collapse interactions
- **Git list**: `ListView`
  - React to highlighted/selected events to update preview
- **Preview**: `RichLog`
  - Textual docs confirm **RichLog is focusable and scrollable** and can append Rich renderables / strings.

---

## 4) Interaction & keybindings

### 4.1 Global keys

- `q`: quit
- `r`: refresh filesystem + git status + preview of current selection
- `Tab` / `Shift+Tab`: focus cycle (use Textual’s focus system; widgets must be focusable)

### 4.2 File Tree pane keys

- `Up/Down`: move selection
- `Left`: collapse folder / move to parent behavior (implementation choice)
- `Right`: expand folder / move into
- `Enter`: toggle expand/collapse if directory; if file, keep selection

**On selection change**: update Preview following preview rules.

### 4.3 Git pane keys

- `Up/Down`: move selection
- Optional `Enter`: “pin” selection (not required; highlight alone may update preview)

**On selection change**: preview shows diff for that file (always diff mode here).

### 4.4 Preview pane keys

- `Up/Down`: scroll
- `PageUp/PageDown`: faster scroll
- No editing keys; preview is strictly read-only.

---

## 5) Git model (single list, lazygit-like)

### 5.1 Data source (git CLI only)

Use git CLI. Recommended commands:

- repo check: `git rev-parse --is-inside-work-tree`
- status: `git status --porcelain=v1 -z` (machine-friendly)

Parse porcelain `XY` status:

- `X` = index status (staged)
- `Y` = working tree status (unstaged)

Examples:

- `" M"` = modified unstaged
- `"M "` = modified staged
- `"MM"` = modified staged + unstaged
- `"??"` = untracked (you didn’t ask, but it will appear; decide handling below)

### 5.2 Git pane display format

Single flat list (no grouping), sorted:

- directories first? (optional)
- then files alphabetically

Each row shows:

- `XY` (two chars)
- space
- path (relative to repo root or cwd; pick one—recommend **relative to cwd** since tree is cwd-rooted)

Example:

- ` M src/app.py`
- `M  README.md`
- `?? notes.txt`

### 5.3 Git status overlay in file tree (recommended)

Even though you didn’t explicitly ask, it improves workflow:

- Show a small status marker next to file names in the tree if present in status map.
- For directories, show marker if any descendant changed (optional).

---

## 6) Preview rules (core UX)

### 6.1 When selection comes from File Tree

Let `path` be selected file.

1. If `path` is **a directory**: preview shows a short informational message (e.g., “Directory: …”).
2. If `path` is **a file**:
   - If file is **unchanged** (not in git status map): show **raw content**
   - If file is **changed/staged** (in git status map): show **diff by default**

### 6.2 When selection comes from Git pane

Always show **diff** (or a message if diff can’t be produced).

### 6.3 “Same default as lazygit” diff choice

Use this deterministic rule:

- If file has **unstaged changes** (`Y != " "`): show `git diff` (unstaged diff)
- Else if file has **staged changes** (`X != " "`): show `git diff --cached`
- Else: fallback to raw (should be rare if list is correct)

### 6.4 Diff generation commands

(All read-only.)

- Unstaged diff:
  - `git diff --color=always -- <path>`
- Staged diff:
  - `git diff --cached --color=always -- <path>`

**Rendering approach (simple + good):**

- Keep `--color=always` and render ANSI-colored diff in the preview using Rich/Textual support (recommended for MVP; avoids writing a diff parser).
- Ensure the preview widget can display colored output (RichLog accepts rich renderables / strings; implement ANSI-to-rich conversion if needed).

### 6.5 Untracked files

You didn’t request untracked explicitly; two acceptable options:

- Option A (simpler): treat untracked as “changed” but preview **raw** (since there is no baseline)
- Option B (more git-like): show “diff vs empty” using:
  - `git diff --no-index --color=always /dev/null -- <path>`
    Pick A for MVP unless you strongly want the diff look.

### 6.6 Refusal rules (large)

Before showing raw or diff:

- If `os.stat(path).st_size > MAX_FILE_BYTES`: refuse raw preview
- If diff output grows beyond `MAX_DIFF_BYTES` or `MAX_DIFF_LINES`: refuse diff preview

---

## 7) Refresh & responsiveness

### 7.1 Refresh trigger

- On startup: build tree + load git status
- On `r`: rebuild/reload both

### 7.2 Non-blocking UI

- Git diff calls can be slow; run them in a background task (async) and update preview when complete.
- If user changes selection while diff is running:
  - cancel previous task (or ignore its result if it finishes late)
- Preview should show “Loading diff…” while waiting.

---

## 8) Project/packaging constraints (uv, Python 3.11+)

### 8.1 Packaging

- Use `uv` with a `pyproject.toml`
- Provide console script entrypoint:
  - `claude-tui = package.module:main`

### 8.2 Dependencies (MVP)

- `textual`
- (optional) `rich` is already a dependency of Textual, but you can import Rich types if needed.

---

## 9) Suggested internal structure (for coding agent)

Modules:

- `app.py`: Textual `App` class, compose layout, bindings, wiring events
- `git.py`: repo detection, status parsing, diff retrieval (subprocess wrapper)
- `fs_tree.py`: build tree model from cwd, map nodes → paths
- `preview.py`: logic “raw vs diff”, size checks, render-to-preview
- `models.py`: dataclasses for `GitItem(path, x, y, ...)`

Key behaviors to implement:

- A single source of truth: `status_map: dict[path, XY]`
- Preview controller function:
  - `render_preview(source_pane, path) -> PreviewContent`

---

## 10) Acceptance criteria (MVP)

1. Launch inside a git repo: app opens with 3 panes and correct proportions.
2. `Tab` cycles focus across the 3 panes; focused pane visually highlighted.
3. File tree supports expand/collapse and selection changes with arrows.
4. Git pane lists changed/staged files with `XY` status and path.
5. Selecting an unchanged file in tree shows raw content (read-only).
6. Selecting a changed/staged file shows diff by default with `+/-` and color.
7. Large file preview is refused with a clear message.
8. No action modifies files or git state (audit: only `git status`, `git diff`, `git rev-parse` commands executed).

---

## 11) Open “small” decision to confirm (1 choice)

Do you want the app to **exit** if not in a git repo, or start with Git pane disabled?

- You originally said “single repo” (A), so I’d spec: **exit with message**. Confirm.

If you confirm that one point, I can format this into a final “handoff document” with:

- explicit command list,
- exact event flows (Tree highlighted → preview update),
- and a stepwise implementation plan for the coding agent.
