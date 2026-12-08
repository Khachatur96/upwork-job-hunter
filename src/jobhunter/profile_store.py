"""RAG over YOUR material (CV, projects, past proposals) in ChromaDB ("find by meaning")."""

import hashlib
from pathlib import Path

import chromadb

COLLECTION = "freelancer_profile"


def chunk_markdown(text: str, max_chars: int = 800) -> list[str]:
    """Split on '## ' headings, then on blank lines if a section is still too long."""
    sections: list[str] = []
    current: list[str] = []
    for line in text.splitlines():
        if line.startswith("## ") and current:
            sections.append("\n".join(current).strip())
            current = []
        current.append(line)
    if current:
        sections.append("\n".join(current).strip())

    chunks: list[str] = []
    for sec in filter(None, sections):
        if len(sec) <= max_chars:
            chunks.append(sec)
            continue
        buf = ""
        for para in sec.split("\n\n"):
            if buf and len(buf) + len(para) > max_chars:
                chunks.append(buf.strip())
                buf = ""
            buf += para + "\n\n"
        if buf.strip():
            chunks.append(buf.strip())
    return chunks


class ProfileStore:
    def __init__(self, client: chromadb.ClientAPI, embedding_function=None):
        kwargs = {"embedding_function": embedding_function} if embedding_function else {}
        self.collection = client.get_or_create_collection(COLLECTION, **kwargs)

    @classmethod
    def persistent(cls, path: Path, embedding_function=None) -> "ProfileStore":
        return cls(chromadb.PersistentClient(path=str(path)), embedding_function)

    def index_directory(self, profile_dir: Path) -> int:
        """(Re)index every .md file in profile_dir. Returns number of chunks stored."""
        ids, docs, metas = [], [], []
        for path in sorted(Path(profile_dir).glob("*.md")):
            for i, chunk in enumerate(chunk_markdown(path.read_text())):
                digest = hashlib.sha1(chunk.encode()).hexdigest()[:10]
                ids.append(f"{path.stem}-{i}-{digest}")
                docs.append(chunk)
                metas.append({"source": path.name})
        # Replace old content so edits to your CV don't leave stale chunks behind.
        existing = self.collection.get()["ids"]
        if existing:
            self.collection.delete(ids=existing)
        if ids:
            self.collection.upsert(ids=ids, documents=docs, metadatas=metas)
        return len(ids)

    def search(self, query: str, k: int = 4) -> list[str]:
        count = self.collection.count()
        if count == 0:
            return []
        res = self.collection.query(query_texts=[query], n_results=min(k, count))
        return res["documents"][0]
