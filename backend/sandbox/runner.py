
import json
import os
import resource
import subprocess
import sys
import tempfile

from pathlib import Path
from time import perf_counter

import xml.etree.ElementTree as ET


def read_test_counts():

    report = Path("results.xml")

    if not report.exists():
        return None

    root = ET.parse(report).getroot()

    counts = {
        "total": 0,
        "passed": 0,
        "failed": 0,
        "errors": 0,
        "skipped": 0
    }

    for case in root.iter("testcase"):

        counts["total"] += 1

        if case.find("error") is not None:

            counts["errors"] += 1

        elif case.find("failure") is not None:

            counts["failed"] += 1

        elif case.find("skipped") is not None:

            counts["skipped"] += 1

        else:

            counts["passed"] += 1

    return counts


def read_coverage():

    report = Path("coverage.json")

    if not report.exists():
        return None

    data = json.loads(
        report.read_text(encoding="utf-8")
    )

    target = next(
        (
            value
            for name, value in data["files"].items()
            if Path(name).name == "target_module.py"
        ),
        None
    )

    if target is None:
        return None

    summary = target["summary"]

    statements = summary["num_statements"]

    branches = summary.get("num_branches", 0)

    statement_coverage = (

        round(
            summary["covered_lines"]
            / statements * 100,
            2
        )

        if statements else None
    )

    branch_coverage = (

        round(
            summary["covered_branches"]
            / branches * 100,
            2
        )

        if branches else None
    )

    return {
        "statements": statements,
        "covered_statements": summary["covered_lines"],
        "statement_coverage": statement_coverage,
        "branch_coverage": branch_coverage,
        "missing_lines": target["missing_lines"],
        "missing_branches": target.get(
            "missing_branches", []
        )
    }


def execute_tests(payload):

    source = payload["source_code"]
    tests = payload["test_code"]

    if (
        not isinstance(source, str)
        or not isinstance(tests, str)
        or not 1 <= len(source) <= 12000
        or not 1 <= len(tests) <= 20000
    ):
        raise ValueError("Invalid test artifact")

    started_at = perf_counter()

    # Limit individual output files to 2 MiB.

    resource.setrlimit(
        resource.RLIMIT_FSIZE,
        (2097152, 2097152)
    )

    with tempfile.TemporaryDirectory(
        dir="/tmp"
    ) as directory:

        os.chdir(directory)

        Path("target_module.py").write_text(
            source,
            encoding="utf-8"
        )

        Path("test_generated.py").write_text(
            tests,
            encoding="utf-8"
        )

        command = [
            sys.executable,
            "-m",
            "coverage",
            "run",
            "--branch",
            "--source=target_module",
            "-m",
            "pytest",
            "test_generated.py",
            "-q",
            "--tb=short",
            "-p",
            "no:cacheprovider",
            "--junitxml=results.xml"
        ]

        try:

            with open("test.log", "wb") as log:

                completed = subprocess.run(
                    command,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    timeout=20,
                    check=False
                )

        except subprocess.TimeoutExpired:

            return {
                "status": "timeout",
                "tests": None,
                "coverage": None,
                "duration_ms": round(
                    (perf_counter() - started_at) * 1000,
                    2
                )
            }

        # Convert coverage data into JSON.

        coverage_result = subprocess.run(
            [
                sys.executable,
                "-m",
                "coverage",
                "json",
                "-o",
                "coverage.json"
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
            check=False
        )

        exit_code = completed.returncode

        counts = read_test_counts()

        statuses = {
            0: "passed",
            1: "failed",
            5: "no_tests_collected"
        }

        status = statuses.get(
            exit_code,
            "execution_error"
        )

        if exit_code == 0 and (
            not counts
            or counts["passed"] == 0
        ):

            status = "no_tests_passed"

        with open("test.log", "rb") as log:

            output = log.read(8000).decode(
                "utf-8",
                errors="replace"
            )

        return {
            "status": status,
            "pytest_exit_code": exit_code,
            "tests": counts,
            "coverage": (
                read_coverage()
                if coverage_result.returncode == 0
                else None
            ),
            "output": output,
            "duration_ms": round(
                (perf_counter() - started_at) * 1000,
                2
            )
        }


def main():

    try:

        raw = sys.stdin.buffer.read(250001)

        if len(raw) > 250000:

            raise ValueError("Artifact too large")

        payload = json.loads(raw)

        result = execute_tests(payload)

    except Exception as error:

        result = {
            "status": "execution_error",
            "error": str(error)[:1000]
        }

    print(json.dumps(result))


if __name__ == "__main__":

    main()
