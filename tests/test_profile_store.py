from jobhunter.profile_store import chunk_markdown


def test_chunk_splits_on_headings():
    text = "# Title\n\nintro\n\n## A\nalpha\n\n## B\nbeta"
    chunks = chunk_markdown(text)
    assert chunks == ["# Title\n\nintro", "## A\nalpha", "## B\nbeta"]


def test_chunk_splits_long_sections():
    para = "word " * 100  # ~500 chars
    chunks = chunk_markdown(f"## Long\n{para}\n\n{para}\n\n{para}", max_chars=800)
    assert len(chunks) >= 2
    assert all(len(c) <= 1100 for c in chunks)


def test_search_finds_relevant_experience(store):
    hits = store.search("RAG vector database chatbot for a book collection", k=2)
    assert any("RAG" in h for h in hits)


def test_reindex_replaces_old_chunks(store, settings):
    first = store.collection.count()
    store.index_directory(settings.profile_dir)
    assert store.collection.count() == first
