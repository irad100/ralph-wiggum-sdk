"""Completion detection for Ralph Loop."""

import re


def check_completion(text: str, expected_promise: str) -> bool:
    """Check if text contains a completion promise matching the expected value.

    Looks for pattern: <promise>TEXT</promise>
    - Tags are case-insensitive
    - Content is compared with normalized whitespace

    Args:
        text: The text to search for the promise
        expected_promise: The expected promise text to match

    Returns:
        True if matching promise found, False otherwise
    """
    if not text or not expected_promise:
        return False

    # Pattern to match <promise>...</promise> (case-insensitive tags)
    pattern = r"<promise>(.*?)</promise>"
    matches = re.findall(pattern, text, re.IGNORECASE | re.DOTALL)

    # Normalize expected promise (strip whitespace)
    expected_normalized = " ".join(expected_promise.split())

    for match in matches:
        # Normalize found promise
        found_normalized = " ".join(match.split())

        if found_normalized == expected_normalized:
            return True

    return False


def extract_promise(text: str) -> str | None:
    """Extract the promise text from a completion tag.

    Args:
        text: The text to search for a promise

    Returns:
        The promise text if found, None otherwise
    """
    if not text:
        return None

    pattern = r"<promise>(.*?)</promise>"
    match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)

    if match:
        return match.group(1).strip()

    return None
