
import re


HUNK_PATTERN = re.compile(
    r"^@@ -(\d+)(?:,(\d+))?"
    r" \+(\d+)(?:,(\d+))? @@"
)


def parse_patch(patch: str):

    changed_lines = []

    old_line = 0
    new_line = 0

    old_expected = 0
    new_expected = 0

    old_seen = 0
    new_seen = 0

    in_hunk = False

    def validate_hunk():

        if in_hunk and (
            old_seen != old_expected
            or new_seen != new_expected
        ):
            raise ValueError(
                "Incomplete or invalid diff hunk"
            )

    for raw_line in patch.split("\n"):

        header = HUNK_PATTERN.match(raw_line)

        if header:

            validate_hunk()

            old_line = int(header.group(1))
            new_line = int(header.group(3))

            old_expected = int(
                header.group(2) or "1"
            )

            new_expected = int(
                header.group(4) or "1"
            )

            old_seen = 0
            new_seen = 0

            in_hunk = True

            continue

        if not in_hunk:
            continue

        if raw_line.startswith("\\ "):
            continue

        # Context lines exist on both sides.

        if raw_line.startswith(" "):

            old_line += 1
            new_line += 1

            old_seen += 1
            new_seen += 1

        # Added lines belong to the new file.

        elif raw_line.startswith("+"):

            changed_lines.append({
                "side": "RIGHT",
                "line": new_line,
                "type": "added",
                "content": raw_line[1:]
            })

            new_line += 1
            new_seen += 1

        # Removed lines belong to the old file.

        elif raw_line.startswith("-"):

            changed_lines.append({
                "side": "LEFT",
                "line": old_line,
                "type": "deleted",
                "content": raw_line[1:]
            })

            old_line += 1
            old_seen += 1

        elif raw_line:

            raise ValueError(
                "Unsupported diff line"
            )

    if not in_hunk:

        raise ValueError(
            "No unified diff hunk found"
        )

    validate_hunk()

    return changed_lines
