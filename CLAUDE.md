# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Ralph Wiggum SDK is a Python library that implements an iterative development loop using the Claude Agent SDK. It allows Claude to see and build upon its previous work across multiple iterations until a completion condition is met.

## Commands

```bash
# Install dependencies
uv sync

# Type checking
ty check

# Lint and format
ruff check src/
ruff format src/
```

## Architecture

The library is built around a **stop-hook mechanism** that intercepts Claude's stop events and optionally re-feeds the prompt to continue iteration.

### Core Components

- **`RalphLoop`** (`loop.py`): Main entry point. Configures the Claude SDK client with a custom stop hook and manages the iteration lifecycle. Uses async iteration to yield messages.

- **Stop Hook** (`loop.py:_create_stop_hook`): The key mechanism. When Claude attempts to stop, the hook:
  1. Reads current state from the file
  2. Checks for completion promise in the last assistant message
  3. If not complete and under max iterations, increments iteration counter and returns a `systemMessage` to continue
  4. If complete or at max iterations, deletes state and allows stop

- **`LoopState`** (`state.py`): Dataclass representing loop state (iteration count, completion promise, prompt, etc.)

- **State Persistence** (`state.py`): File-based state using markdown with YAML frontmatter at `.ralph-loop/ralph-loop.local.md`. The prompt is stored in the markdown body.

- **Completion Detection** (`completion.py`): Regex-based extraction and matching of `<promise>...</promise>` tags in Claude's output.

### Flow

1. `RalphLoop.run()` creates initial state file and starts Claude SDK client
2. Client runs with configured stop hook
3. On each stop attempt, hook checks completion or max iterations
4. If neither met, hook returns new `systemMessage` with iteration info and original prompt
5. Loop continues until completion promise matched or max iterations reached
6. State file is cleaned up on completion or cancellation
