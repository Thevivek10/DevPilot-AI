
def chunk_code(
    content: str,
    file_path: str,
    chunk_size: int = 50,
    overlap: int = 10
):
    if chunk_size <= 0:
        raise ValueError("Chunk size must be positive")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("Invalid overlap")

    lines = content.splitlines()

    chunks = []
    start = 0

    while start < len(lines):
        end = min(start + chunk_size, len(lines))

        chunk = {
            "chunk_id": len(chunks) + 1,
            "file_path": file_path,
            "start_line": start + 1,
            "end_line": end,
            "content": "\n".join(lines[start:end])
        }

        chunks.append(chunk)

        if end == len(lines):
            break

        start = end - overlap

    return chunks
