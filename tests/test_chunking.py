from profile_ai.chunking import split_text


def test_split_text_returns_normalized_chunks():
    text = " ".join(["word"] * 1200)

    chunks = split_text(text)

    assert chunks
    assert all(chunk.strip() == " ".join(chunk.split()) for chunk in chunks)
