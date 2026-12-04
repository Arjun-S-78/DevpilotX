"""Safe repository traversal and deterministic file classification."""

from dataclasses import dataclass
import hashlib
from pathlib import Path

IGNORED_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".venv",
    "venv",
    "env",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    "dist",
    "build",
    ".next",
    ".vite",
}

MAX_FILE_BYTES = 1024 * 1024  # 1 MB safety limit per source file

EXTENSION_LANGUAGE_MAP = {
    ".py": "python",
    ".pyi": "python",
    ".yml": "yaml",
    ".yaml": "yaml",
    ".json": "json",
    ".md": "markdown",
    ".toml": "toml",
    ".sql": "sql",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".js": "javascript",
    ".jsx": "javascript",
    ".sh": "shell",
    ".txt": "text",
}


@dataclass(slots=True)
class ClassifiedFile:
    """Metadata and safe content for a discovered repository file."""

    relative_path: str
    language: str
    file_type: str
    size_bytes: int
    line_count: int
    content_hash: str
    content_text: str | None


def _classify_language_and_type(rel_path: str) -> tuple[str, str]:
    path_obj = Path(rel_path)
    name_lower = path_obj.name.lower()
    suffix = path_obj.suffix.lower()

    if name_lower == "dockerfile" or name_lower.startswith("dockerfile."):
        return "docker", "config"
    if name_lower.startswith("docker-compose"):
        return "yaml", "config"

    language = EXTENSION_LANGUAGE_MAP.get(suffix, "other")

    parts_lower = [part.lower() for part in path_obj.parts]
    if "tests" in parts_lower or "test" in parts_lower or name_lower.startswith("test_") or name_lower.endswith("_test.py"):
        file_type = "test"
    elif name_lower in {"openapi.yaml", "openapi.yml", "openapi.json", "swagger.yaml", "swagger.json"}:
        file_type = "spec"
    elif language in {"yaml", "toml"} or name_lower in {"requirements.txt", "package.json", "pyproject.toml", ".env.example"}:
        file_type = "config"
    elif language == "markdown":
        file_type = "documentation"
    elif language in {"python", "typescript", "javascript", "sql"}:
        file_type = "source"
    else:
        file_type = "other"

    return language, file_type


def discover_and_classify_files(repo_root: Path) -> list[ClassifiedFile]:
    """Safely walk a repository root, skip binary/ignored files, and classify each file."""
    resolved_root = repo_root.resolve()
    discovered: list[ClassifiedFile] = []

    for path in sorted(resolved_root.rglob("*")):
        if not path.is_file():
            continue

        # Prevent symlink escape outside the repository root
        try:
            resolved_file = path.resolve()
            resolved_file.relative_to(resolved_root)
        except ValueError:
            continue

        rel_parts = resolved_file.relative_to(resolved_root).parts
        if any(part in IGNORED_DIRS for part in rel_parts):
            continue

        rel_posix = resolved_file.relative_to(resolved_root).as_posix()
        size_bytes = resolved_file.stat().st_size
        language, file_type = _classify_language_and_type(rel_posix)

        if size_bytes > MAX_FILE_BYTES:
            discovered.append(
                ClassifiedFile(
                    relative_path=rel_posix,
                    language=language,
                    file_type=file_type,
                    size_bytes=size_bytes,
                    line_count=0,
                    content_hash="",
                    content_text=None,
                )
            )
            continue

        raw_bytes = resolved_file.read_bytes()
        if b"\x00" in raw_bytes:
            # Skip binary content safely
            continue

        content_text = raw_bytes.decode("utf-8", errors="replace")
        content_hash = hashlib.sha256(raw_bytes).hexdigest()
        line_count = content_text.count("\n") + (1 if content_text and not content_text.endswith("\n") else 0)

        discovered.append(
            ClassifiedFile(
                relative_path=rel_posix,
                language=language,
                file_type=file_type,
                size_bytes=size_bytes,
                line_count=line_count,
                content_hash=content_hash,
                content_text=content_text,
            )
        )

    return discovered
