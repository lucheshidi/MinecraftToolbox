"""Set the Git revision suffix in project metadata for a CI build."""
import argparse
import re
from pathlib import Path


PROJECT_CONFIG = Path(__file__).resolve().parents[1] / "src" / "project_config.py"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--commit", required=True)
    commit = parser.parse_args().commit.strip()
    if not re.fullmatch(r"[0-9a-fA-F]{7,40}", commit):
        parser.error("commit must be a Git SHA with 7 to 40 hexadecimal characters")

    content = PROJECT_CONFIG.read_text(encoding="utf-8")
    updated, replacements = re.subn(
        r'^BUILD_COMMIT = ".*"$',
        f'BUILD_COMMIT = "{commit[:7].lower()}"',
        content,
        count=1,
        flags=re.MULTILINE,
    )
    if replacements != 1:
        raise RuntimeError(f"Could not find BUILD_COMMIT in {PROJECT_CONFIG}")
    PROJECT_CONFIG.write_text(updated, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
