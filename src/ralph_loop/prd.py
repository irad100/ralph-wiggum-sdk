"""PRD file handling for Ralph Loop."""

from dataclasses import dataclass
from pathlib import Path

from .state import _parse_yaml_frontmatter


@dataclass
class PRDConfig:
    """Configuration loaded from a PRD file."""

    prompt: str
    max_iterations: int | None = None
    completion_promise: str | None = None
    source_file: str | None = None


class PRDError(Exception):
    """Raised when PRD file is invalid or cannot be read."""

    pass


def load_prd(file_path: str | Path) -> PRDConfig:
    """Load a PRD configuration from a markdown file with YAML frontmatter.

    PRD files use markdown with YAML frontmatter format:
    - YAML frontmatter between --- markers
    - Markdown body contains the prompt

    Supported frontmatter fields:
    - max_iterations: int (optional)
    - completion_promise: str (optional)

    Args:
        file_path: Path to the PRD file

    Returns:
        PRDConfig with the loaded configuration

    Raises:
        PRDError: If file cannot be read or is invalid
    """
    path = Path(file_path)

    if not path.exists():
        raise PRDError(f"PRD file not found: {path}")

    if not path.is_file():
        raise PRDError(f"PRD path is not a file: {path}")

    try:
        content = path.read_text()
    except OSError as e:
        raise PRDError(f"Cannot read PRD file: {e}") from e

    frontmatter, prompt = _parse_yaml_frontmatter(content)

    if not prompt.strip():
        raise PRDError("PRD file has no prompt content (empty body)")

    return PRDConfig(
        prompt=prompt.strip(),
        max_iterations=frontmatter.get("max_iterations"),
        completion_promise=frontmatter.get("completion_promise"),
        source_file=str(path.resolve()),
    )
