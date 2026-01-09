"""State management for Ralph Loop using file-based storage."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import re


STATE_FILE_NAME = "ralph-loop.local.md"
STATE_DIR = ".ralph-loop"


@dataclass
class LoopState:
    """Represents the current state of a Ralph Loop."""

    active: bool
    iteration: int
    max_iterations: int | None
    completion_promise: str | None
    started_at: str
    prompt: str
    prd_file: str | None = None


def _get_state_path(cwd: str | None = None) -> Path:
    """Get the path to the state file."""
    base = Path(cwd) if cwd else Path.cwd()
    return base / STATE_DIR / STATE_FILE_NAME


def _parse_yaml_frontmatter(content: str) -> tuple[dict, str]:
    """Parse YAML frontmatter from markdown content.

    Returns (frontmatter_dict, body_content).
    """
    pattern = r"^---\s*\n(.*?)\n---\s*\n(.*)$"
    match = re.match(pattern, content, re.DOTALL)

    if not match:
        return {}, content

    frontmatter_str = match.group(1)
    body = match.group(2).strip()

    # Simple YAML parsing for our known fields
    frontmatter = {}
    for line in frontmatter_str.split("\n"):
        line = line.strip()
        if not line or ":" not in line:
            continue

        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()

        # Remove quotes if present
        if value.startswith('"') and value.endswith('"'):
            value = value[1:-1]
        elif value.startswith("'") and value.endswith("'"):
            value = value[1:-1]

        # Parse specific types
        if value.lower() == "true":
            value = True
        elif value.lower() == "false":
            value = False
        elif value.lower() in ("null", "~", ""):
            value = None
        elif value.isdigit():
            value = int(value)

        frontmatter[key] = value

    return frontmatter, body


def _format_yaml_value(value) -> str:
    """Format a value for YAML output."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        # Quote strings that might need it
        if any(c in value for c in ":#{}[]&*!|>'\"%@`"):
            return f'"{value}"'
        return f'"{value}"'
    return str(value)


def state_exists(cwd: str | None = None) -> bool:
    """Check if a Ralph Loop state file exists."""
    return _get_state_path(cwd).exists()


def read_state(cwd: str | None = None) -> LoopState | None:
    """Read the current loop state from the state file.

    Returns None if no state file exists.
    """
    state_path = _get_state_path(cwd)

    if not state_path.exists():
        return None

    content = state_path.read_text()
    frontmatter, prompt = _parse_yaml_frontmatter(content)

    return LoopState(
        active=frontmatter.get("active", False),
        iteration=frontmatter.get("iteration", 1),
        max_iterations=frontmatter.get("max_iterations"),
        completion_promise=frontmatter.get("completion_promise"),
        started_at=frontmatter.get("started_at", ""),
        prompt=prompt,
        prd_file=frontmatter.get("prd_file"),
    )


def write_state(cwd: str | None = None, state: LoopState | None = None) -> None:
    """Write the loop state to the state file."""
    if state is None:
        raise ValueError("state cannot be None")

    state_path = _get_state_path(cwd)

    # Ensure directory exists
    state_path.parent.mkdir(parents=True, exist_ok=True)

    # Build YAML frontmatter
    lines = [
        "---",
        f"active: {_format_yaml_value(state.active)}",
        f"iteration: {_format_yaml_value(state.iteration)}",
        f"max_iterations: {_format_yaml_value(state.max_iterations)}",
        f"completion_promise: {_format_yaml_value(state.completion_promise)}",
        f"started_at: {_format_yaml_value(state.started_at)}",
        f"prd_file: {_format_yaml_value(state.prd_file)}",
        "---",
        "",
        state.prompt,
    ]

    state_path.write_text("\n".join(lines))


def delete_state(cwd: str | None = None) -> bool:
    """Delete the state file.

    Returns True if the file was deleted, False if it didn't exist.
    """
    state_path = _get_state_path(cwd)

    if state_path.exists():
        state_path.unlink()
        return True

    return False


def create_initial_state(
    prompt: str,
    max_iterations: int | None = None,
    completion_promise: str | None = None,
    prd_file: str | None = None,
) -> LoopState:
    """Create a new initial loop state."""
    return LoopState(
        active=True,
        iteration=1,
        max_iterations=max_iterations,
        completion_promise=completion_promise,
        started_at=datetime.now().isoformat(),
        prompt=prompt,
        prd_file=prd_file,
    )
