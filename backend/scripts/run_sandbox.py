
import argparse
import hashlib
import json
import subprocess
import tempfile
import threading
import uuid

from pathlib import Path


IMAGE = "devpilot-test-sandbox:1.0"

MAX_OUTPUT_BYTES = 100000

TIMEOUT_SECONDS = 45


def run_sandbox(artifact: dict):

    source = artifact["source_code"]
    tests = artifact["test_code"]

    if (
        not isinstance(source, str)
        or not isinstance(tests, str)
        or not 1 <= len(source) <= 12000
        or not 1 <= len(tests) <= 20000
    ):
        raise ValueError("Invalid artifact size or type")

    expected_hash = artifact.get("source_sha256")

    actual_hash = hashlib.sha256(
        source.encode("utf-8")
    ).hexdigest()

    if expected_hash and expected_hash != actual_hash:

        raise ValueError("Source snapshot hash mismatch")

    name = f"devpilot-test-{uuid.uuid4().hex}"

    command = [
        "docker",
        "run",
        "--rm",
        "-i",
        "--init",
        "--name", name,
        "--pull", "never",
        "--network", "none",
        "--read-only",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,nodev,size=64m,mode=1777",
        "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges=true",
        "--memory", "512m",
        "--memory-swap", "512m",
        "--cpus", "1",
        "--pids-limit", "64",
        "--user", "10001:10001",
        "--log-driver", "none",
        IMAGE
    ]

    payload = json.dumps({
        "source_code": source,
        "test_code": tests
    }).encode("utf-8")

    output = bytearray()

    truncated = False

    with tempfile.TemporaryFile() as input_file:

        input_file.write(payload)
        input_file.seek(0)

        process = subprocess.Popen(
            command,
            stdin=input_file,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT
        )

        def read_output():

            nonlocal truncated

            while True:

                chunk = process.stdout.read(8192)

                if not chunk:
                    break

                remaining = max(
                    MAX_OUTPUT_BYTES - len(output),
                    0
                )

                output.extend(chunk[:remaining])

                if len(chunk) > remaining:
                    truncated = True

        reader = threading.Thread(
            target=read_output,
            daemon=True
        )

        reader.start()

        timed_out = False

        try:

            process.wait(
                timeout=TIMEOUT_SECONDS
            )

        except subprocess.TimeoutExpired:

            timed_out = True

        finally:

            if process.poll() is None:

                process.kill()

                process.wait(timeout=5)

            # Force cleanup even if the Docker CLI
            # timed out or was interrupted.

            try:

                subprocess.run(
                    ["docker", "rm", "-f", name],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=10,
                    check=False
                )

            except subprocess.TimeoutExpired:

                print(
                    f"Cleanup timed out. Check container: {name}"
                )

            reader.join(timeout=5)

        if reader.is_alive():

            return {
                "status": "execution_error",
                "error": "Output stream did not close"
            }

        process.stdout.close()

    if timed_out:

        return {
            "status": "timeout",
            "container_name": name,
            "error": "Sandbox exceeded execution deadline"
        }

    if truncated:

        return {
            "status": "execution_error",
            "error": "Sandbox output exceeded limit"
        }

    raw = output.decode(
        "utf-8",
        errors="replace"
    )

    if process.returncode != 0:

        return {
            "status": "execution_error",
            "docker_exit_code": process.returncode,
            "output": raw[:8000]
        }

    try:

        report = json.loads(raw)

        if not isinstance(report, dict):
            raise ValueError("Expected JSON object")

        return report

    except ValueError:

        return {
            "status": "execution_error",
            "error": "Invalid sandbox report",
            "output": raw[:8000]
        }


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "artifact",
        help="Path to generated test artifact JSON"
    )

    parser.add_argument(
        "--approved",
        action="store_true"
    )

    args = parser.parse_args()

    if not args.approved:

        parser.error(
            "Inspect the source and tests before using --approved"
        )

    path = Path(args.artifact)

    if path.stat().st_size > 250000:

        parser.error("Artifact file is too large")

    artifact = json.loads(
        path.read_text(encoding="utf-8-sig")
    )

    report = run_sandbox(artifact)

    print(json.dumps(report, indent=2))

    return 0 if report.get("status") == "passed" else 1


if __name__ == "__main__":

    raise SystemExit(main())
