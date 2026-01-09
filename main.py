"""Example usage of the Ralph Loop implementation."""

import asyncio
import sys

from claude_agent_sdk import AssistantMessage, ResultMessage, TextBlock

# Add src to path for local development
sys.path.insert(0, "src")

from ralph_loop import RalphLoop


async def main():
    """Run a simple example of the Ralph Loop."""
    print("Starting Ralph Loop example...")
    print("=" * 60)

    loop = RalphLoop(
        prompt=(
            "Create a file called hello.py that prints 'Hello World'. "
            "Then verify the file exists and contains the correct content. "
            "Output <promise>DONE</promise> when complete."
        ),
        max_iterations=5,
        completion_promise="DONE",
    )

    try:
        async for message in loop.run():
            if isinstance(message, AssistantMessage):
                for block in message.content:
                    if isinstance(block, TextBlock):
                        print(f"Claude: {block.text}")
            elif isinstance(message, ResultMessage):
                print("=" * 60)
                print(f"Loop completed after {message.num_turns} turns")
                if message.total_cost_usd:
                    print(f"Total cost: ${message.total_cost_usd:.4f}")

    except KeyboardInterrupt:
        print("\nCancelling loop...")
        await loop.cancel()
        print("Loop cancelled.")


if __name__ == "__main__":
    asyncio.run(main())
