"""Main RalphLoop implementation using Claude Agent SDK."""

import json
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any, Literal, Self

from claude_agent_sdk import ClaudeSDKClient, ClaudeAgentOptions, HookMatcher
from claude_agent_sdk.types import Message

from .completion import check_completion
from .prd import load_prd
from .state import (
    LoopState,
    create_initial_state,
    delete_state,
    read_state,
    state_exists,
    write_state,
)


def _read_transcript(transcript_path: str) -> list[dict]:
    """Read the JSONL transcript file and return list of messages."""
    messages = []
    path = Path(transcript_path)

    if not path.exists():
        return messages

    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    messages.append(json.loads(line))
                except json.JSONDecodeError:
                    continue

    return messages


def _get_last_assistant_text(transcript: list[dict]) -> str:
    """Extract text content from the last assistant message in transcript."""
    # Find the last assistant message
    for msg in reversed(transcript):
        if msg.get("role") == "assistant":
            content = msg.get("message", {}).get("content", [])
            if isinstance(content, list):
                # Concatenate all text blocks
                text_parts = []
                for block in content:
                    if isinstance(block, dict) and block.get("type") == "text":
                        text_parts.append(block.get("text", ""))
                return " ".join(text_parts)
            elif isinstance(content, str):
                return content

    return ""


def _create_stop_hook(cwd: str):
    """Create a stop hook that implements the Ralph Loop logic."""

    async def stop_hook(
        input_data: dict[str, Any], tool_use_id: str | None, context: Any
    ) -> dict[str, Any]:
        """Stop hook that checks for completion and re-feeds prompt if not done."""
        state = read_state(cwd)

        if not state or not state.active:
            return {}  # No active loop, allow stop

        # Read transcript and get last assistant message
        transcript_path = input_data.get("transcript_path", "")
        transcript = _read_transcript(transcript_path)
        last_message = _get_last_assistant_text(transcript)

        # Check for completion promise
        if state.completion_promise:
            if check_completion(last_message, state.completion_promise):
                delete_state(cwd)
                return {}  # Complete, allow stop

        # Check max iterations
        if state.max_iterations and state.iteration >= state.max_iterations:
            delete_state(cwd)
            return {}  # Max iterations reached, allow stop

        # Continue loop: increment iteration and re-feed prompt
        state.iteration += 1
        write_state(cwd, state)

        # Build iteration message
        iteration_msg = f"🔄 Ralph iteration {state.iteration}"
        if state.max_iterations:
            iteration_msg += f" of {state.max_iterations}"
        if state.completion_promise:
            iteration_msg += (
                f" | Output <promise>{state.completion_promise}</promise> when done"
            )

        return {
            "systemMessage": f"{iteration_msg}\n\n{state.prompt}",
        }

    return stop_hook


class RalphLoop:
    """Implements the Ralph Wiggum Loop using Claude Agent SDK.

    The loop iteratively feeds the same prompt to Claude, allowing it to
    see and build upon its previous work until a completion condition is met.

    Example:
        ```python
        async def main():
            loop = RalphLoop(
                prompt="Build a REST API. Output <promise>DONE</promise> when complete.",
                max_iterations=10,
                completion_promise="DONE"
            )

            async for message in loop.run():
                print(message)
        ```
    """

    def __init__(
        self,
        prompt: str,
        max_iterations: int | None = None,
        completion_promise: str | None = None,
        cwd: str | None = None,
        permission_mode: Literal["default", "acceptEdits", "plan", "bypassPermissions"] = "acceptEdits",
    ):
        """Initialize a Ralph Loop.

        Args:
            prompt: The prompt to feed to Claude each iteration
            max_iterations: Maximum number of iterations (None for unlimited)
            completion_promise: Text that Claude must output to complete the loop
            cwd: Working directory (defaults to current directory)
            permission_mode: Permission mode for Claude Agent SDK
        """
        self.prompt = prompt
        self.max_iterations = max_iterations
        self.completion_promise = completion_promise
        self.cwd = cwd or str(Path.cwd())
        self.permission_mode = permission_mode
        self.prd_file: str | None = None
        self._client: ClaudeSDKClient | None = None

    @classmethod
    def from_prd(
        cls,
        prd_file: str | Path,
        max_iterations: int | None = None,
        completion_promise: str | None = None,
        cwd: str | None = None,
        permission_mode: Literal[
            "default", "acceptEdits", "plan", "bypassPermissions"
        ] = "acceptEdits",
    ) -> Self:
        """Create a RalphLoop from a PRD file.

        PRD files use markdown with YAML frontmatter format:

        ```markdown
        ---
        max_iterations: 10
        completion_promise: DONE
        ---

        Your prompt content here...
        ```

        Args:
            prd_file: Path to the PRD file
            max_iterations: Override max_iterations from PRD (optional)
            completion_promise: Override completion_promise from PRD (optional)
            cwd: Working directory (defaults to current directory)
            permission_mode: Permission mode for Claude Agent SDK

        Returns:
            Configured RalphLoop instance

        Raises:
            PRDError: If PRD file cannot be read or is invalid
        """
        config = load_prd(prd_file)

        # Apply overrides (explicit params take precedence over PRD)
        effective_max_iterations = (
            max_iterations if max_iterations is not None else config.max_iterations
        )
        effective_completion_promise = (
            completion_promise
            if completion_promise is not None
            else config.completion_promise
        )

        instance = cls(
            prompt=config.prompt,
            max_iterations=effective_max_iterations,
            completion_promise=effective_completion_promise,
            cwd=cwd,
            permission_mode=permission_mode,
        )

        # Store PRD file path for state tracking
        instance.prd_file = config.source_file

        return instance

    async def run(self) -> AsyncIterator[Message]:
        """Run the Ralph Loop, yielding messages from each iteration.

        Creates the state file, initializes the client with the stop hook,
        and runs until completion or max iterations.

        Yields:
            Message objects from the Claude Agent SDK
        """
        # Create initial state
        initial_state = create_initial_state(
            prompt=self.prompt,
            max_iterations=self.max_iterations,
            completion_promise=self.completion_promise,
            prd_file=self.prd_file,
        )
        write_state(self.cwd, initial_state)

        # Build iteration message for first run
        iteration_msg = "🔄 Ralph iteration 1"
        if self.max_iterations:
            iteration_msg += f" of {self.max_iterations}"
        if self.completion_promise:
            iteration_msg += (
                f" | Output <promise>{self.completion_promise}</promise> when done"
            )

        full_prompt = f"{iteration_msg}\n\n{self.prompt}"

        # Configure options with stop hook
        options = ClaudeAgentOptions(
            permission_mode=self.permission_mode,
            cwd=self.cwd,
            hooks={
                "Stop": [HookMatcher(hooks=[_create_stop_hook(self.cwd)])],
            },
        )

        # Run the client
        try:
            async with ClaudeSDKClient(options=options) as client:
                self._client = client
                await client.query(full_prompt)

                async for message in client.receive_messages():
                    yield message
        finally:
            self._client = None
            # Clean up state file if it still exists
            if state_exists(self.cwd):
                delete_state(self.cwd)

    async def cancel(self) -> None:
        """Cancel the running loop by deleting the state file."""
        delete_state(self.cwd)
        if self._client:
            await self._client.interrupt()

    @staticmethod
    def is_active(cwd: str | None = None) -> bool:
        """Check if a Ralph Loop is currently active.

        Args:
            cwd: Working directory to check (defaults to current directory)

        Returns:
            True if a loop is active, False otherwise
        """
        return state_exists(cwd)

    @staticmethod
    def get_state(cwd: str | None = None) -> LoopState | None:
        """Get the current loop state.

        Args:
            cwd: Working directory to check (defaults to current directory)

        Returns:
            Current LoopState or None if no active loop
        """
        return read_state(cwd)
