from __future__ import annotations


def split_text(text: str, chunk_size: int = 900, overlap: int = 120) -> list[str]:
    text = " ".join(text.split())
    if not text:
        return []
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        chunk = text[start:end]
        if end < len(text):
            last_space = chunk.rfind(" ")
            if last_space > chunk_size * 0.5:
                end = start + last_space
                chunk = text[start:end]
        cleaned = chunk.strip()
        if cleaned:
            chunks.append(cleaned)
        if end >= len(text):
            break
        start = max(0, end - overlap)
    return chunks
