from __future__ import annotations

import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DIRECT_REQUIREMENTS_FILE = PROJECT_ROOT / "requirements.in"
LOCKED_REQUIREMENTS_FILE = PROJECT_ROOT / "requirements.txt"
ENV_FILE = PROJECT_ROOT / ".env"
ENV_EXAMPLE_FILE = PROJECT_ROOT / ".env.example"


def load_direct_requirements() -> dict[str, str]:
    """Read the human-maintained direct dependency list."""
    requirements: dict[str, str] = {}

    for raw_line in DIRECT_REQUIREMENTS_FILE.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        package_name, separator, expected_version = line.partition("==")
        if not separator or not package_name or not expected_version:
            raise ValueError(
                f"Unsupported requirement format in {DIRECT_REQUIREMENTS_FILE.name}: {line}"
            )

        requirements[package_name] = expected_version

    return requirements


def check_direct_dependencies() -> list[str]:
    """Compare installed direct packages with the validated versions."""
    errors: list[str] = []

    for package_name, expected_version in load_direct_requirements().items():
        try:
            installed_version = version(package_name)
        except PackageNotFoundError:
            errors.append(f"{package_name} is not installed (expected {expected_version})")
            continue

        if installed_version != expected_version:
            errors.append(
                f"{package_name} version is {installed_version} (expected {expected_version})"
            )
            continue

        print(f"[OK] {package_name}=={installed_version}")

    return errors


def main() -> int:
    print(f"Python executable: {sys.executable}")
    print(f"Python version: {sys.version.split()[0]}")

    if not ENV_EXAMPLE_FILE.exists():
        print("[ERROR] .env.example is missing")
        return 1

    if not LOCKED_REQUIREMENTS_FILE.exists():
        print("[ERROR] requirements.txt is missing")
        return 1

    errors = check_direct_dependencies()

    if ENV_FILE.exists():
        print("[OK] .env exists (its secret values were not read)")
    else:
        print("[WARN] .env is missing; copy .env.example before using local configuration")

    if errors:
        print("\nEnvironment check failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    print("\nEnvironment check passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
