import os
import subprocess
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]

TEST_DATABASE_URL = (
    "postgresql+psycopg://"
    "ragcite_test:ragcite_test_password"
    "@127.0.0.1:5433/ragcite_test"
    "?connect_timeout=5&gssencmode=disable"
)


def build_test_environment():
    environment = os.environ.copy()

    environment.update(
        {
            "APP_ENV": "testing",
            "DEBUG": "false",
            "DATABASE_URL": TEST_DATABASE_URL,
            "JWT_SECRET": ("ragcite-integration-test-secret-not-for-production"),
            "JWT_ACCESS_TOKEN_EXPIRE_MINUTES": "60",
            "GEMINI_API_KEY": "",
            "GROQ_API_KEY": "",
            "RECOVER_INTERRUPTED_JOBS_ON_STARTUP": "false",
            "RATE_LIMIT_ENABLED": "true",
            "LOG_LEVEL": "WARNING",
            "LOG_JSON": "false",
        }
    )

    return environment


def run_command(arguments, environment):
    subprocess.run(
        [sys.executable, *arguments],
        cwd=BACKEND_DIR,
        env=environment,
        check=True,
    )


def main():
    environment = build_test_environment()

    print(
        "Running integration tests against ragcite_test on port 5433",
        flush=True,
    )

    run_command(
        ["-m", "alembic", "upgrade", "head"],
        environment,
    )

    run_command(
        [
            "-m",
            "pytest",
            "tests/integration",
            "-m",
            "integration",
            *sys.argv[1:],
        ],
        environment,
    )


if __name__ == "__main__":
    main()
