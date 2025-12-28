"""Repository context utilities."""

import logging
from pathlib import Path

import pathspec

from ..core.context import RepoContext

logger = logging.getLogger(__name__)

# Default patterns to ignore
DEFAULT_IGNORE_PATTERNS = [
    ".git/",
    ".git",
    "__pycache__/",
    "*.pyc",
    ".env",
    ".env.*",
    "node_modules/",
    ".venv/",
    "venv/",
    "*.egg-info/",
    "dist/",
    "build/",
    ".idea/",
    ".vscode/",
    "*.log",
    ".DS_Store",
]

# File extensions to include for context
CODE_EXTENSIONS = {
    ".py",
    ".js",
    ".ts",
    ".jsx",
    ".tsx",
    ".java",
    ".go",
    ".rs",
    ".rb",
    ".php",
    ".c",
    ".cpp",
    ".h",
    ".hpp",
    ".cs",
    ".swift",
    ".kt",
    ".scala",
    ".sh",
    ".bash",
    ".zsh",
    ".sql",
    ".html",
    ".css",
    ".scss",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".md",
    ".txt",
    ".xml",
}


def load_repo_context(
    repo_path: Path,
    max_files: int = 50,
    max_file_size: int = 100_000,
) -> RepoContext:
    """Load repository context for agent consumption."""
    repo_path = Path(repo_path).resolve()

    if not repo_path.exists():
        raise FileNotFoundError(f"Repository path not found: {repo_path}")

    if not repo_path.is_dir():
        raise NotADirectoryError(f"Path is not a directory: {repo_path}")

    # Load gitignore patterns
    ignore_spec = _load_gitignore(repo_path)

    # Find relevant files
    relevant_files: list[Path] = []
    file_contents: dict[str, str] = {}

    for file_path in _walk_repo(repo_path, ignore_spec):
        if len(relevant_files) >= max_files:
            break

        if file_path.suffix.lower() not in CODE_EXTENSIONS:
            continue

        try:
            stat = file_path.stat()
            if stat.st_size > max_file_size:
                continue

            content = file_path.read_text(encoding="utf-8", errors="ignore")
            relative_path = file_path.relative_to(repo_path)
            relevant_files.append(relative_path)
            file_contents[str(relative_path)] = content
        except (OSError, UnicodeDecodeError) as e:
            logger.warning(f"Could not read file {file_path}: {e}")
            continue

    # Generate structure summary
    structure_summary = _generate_structure_summary(repo_path, ignore_spec)

    return RepoContext(
        root_path=repo_path,
        relevant_files=relevant_files,
        file_contents=file_contents,
        structure_summary=structure_summary,
    )


def _load_gitignore(repo_path: Path) -> pathspec.PathSpec:
    """Load gitignore patterns."""
    patterns = list(DEFAULT_IGNORE_PATTERNS)

    gitignore_path = repo_path / ".gitignore"
    if gitignore_path.exists():
        try:
            content = gitignore_path.read_text()
            patterns.extend(content.splitlines())
        except OSError:
            pass

    return pathspec.PathSpec.from_lines("gitwildmatch", patterns)


def _walk_repo(
    repo_path: Path,
    ignore_spec: pathspec.PathSpec,
) -> list[Path]:
    """Walk repository and return non-ignored files."""
    files: list[Path] = []

    for item in repo_path.rglob("*"):
        if not item.is_file():
            continue

        try:
            relative = item.relative_to(repo_path)
            if ignore_spec.match_file(str(relative)):
                continue
            files.append(item)
        except ValueError:
            continue

    # Sort by modification time (most recent first)
    files.sort(key=lambda f: f.stat().st_mtime, reverse=True)
    return files


def _generate_structure_summary(
    repo_path: Path,
    ignore_spec: pathspec.PathSpec,
    max_depth: int = 3,
) -> str:
    """Generate a tree-like structure summary."""
    lines: list[str] = [f"{repo_path.name}/"]

    def _add_items(path: Path, prefix: str, depth: int) -> None:
        if depth > max_depth:
            return

        try:
            items = sorted(path.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        except PermissionError:
            return

        # Filter ignored items
        visible_items: list[Path] = []
        for item in items:
            try:
                relative = item.relative_to(repo_path)
                rel_str = str(relative) + ("/" if item.is_dir() else "")
                if not ignore_spec.match_file(rel_str):
                    visible_items.append(item)
            except ValueError:
                continue

        for i, item in enumerate(visible_items):
            is_last = i == len(visible_items) - 1
            connector = "└── " if is_last else "├── "
            name = item.name + ("/" if item.is_dir() else "")
            lines.append(f"{prefix}{connector}{name}")

            if item.is_dir():
                extension = "    " if is_last else "│   "
                _add_items(item, prefix + extension, depth + 1)

    _add_items(repo_path, "", 1)
    return "\n".join(lines[:100])  # Limit output
