#!/usr/bin/env python3
import os
import secrets
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


def generate_key(length: int = 48) -> str:
    # URL-safe random string
    return secrets.token_urlsafe(length)


def ensure_env_file() -> None:
    if not ENV_FILE.exists():
        ENV_FILE.touch()


def read_env() -> str:
    if not ENV_FILE.exists():
        return ""
    return ENV_FILE.read_text()


def write_env(content: str) -> None:
    ENV_FILE.write_text(content)


def set_env_var(content: str, key: str, value: str) -> str:
    lines = content.splitlines()
    out_lines = []
    found = False
    for line in lines:
        if line.strip().startswith(f"{key}="):
            out_lines.append(f"{key}={value}")
            found = True
        else:
            out_lines.append(line)
    if not found:
        out_lines.append(f"{key}={value}")
    return "\n".join(out_lines) + "\n"


def get_current_key() -> str | None:
    content = read_env()
    for line in content.splitlines():
        if line.strip().startswith("DILIGENCE_API_KEY="):
            return line.split("=", 1)[1].strip() or None
    return None


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Generate and set DILIGENCE_API_KEY in .env")
    parser.add_argument("--length", type=int, default=48, help="Key length for token_urlsafe")
    parser.add_argument("--force", action="store_true", help="Overwrite existing key if present")
    parser.add_argument("--print", dest="do_print", action="store_true", help="Print key to stdout after writing")
    args = parser.parse_args()

    ensure_env_file()
    current = get_current_key()
    if current and not args.force:
        print("DILIGENCE_API_KEY already set. Use --force to overwrite.")
        if args.do_print:
            print(current)
        return

    key = generate_key(args.length)
    content = read_env()
    updated = set_env_var(content, "DILIGENCE_API_KEY", key)
    write_env(updated)
    print(f"DILIGENCE_API_KEY set in {ENV_FILE}")
    if args.do_print:
        print(key)


if __name__ == "__main__":
    main()
