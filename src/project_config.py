"""Project-wide build metadata."""

CURRENT_VERSION = "0.1"
BUILD_COMMIT = ""


def launcher_version(commit: str = BUILD_COMMIT) -> str:
    """Return the configured version, with a short Git revision for CI builds."""
    if commit:
        return f"{CURRENT_VERSION}-g{commit[:7]}"
    return CURRENT_VERSION
