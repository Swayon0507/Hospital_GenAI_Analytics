"""Retrieval-augmented generation over CMS documentation.

Corpus:
  * knowledge/*.md - project notes that summarize CMS documentation, split by "## " section
  * data/docs/*.pdf - original CMS documents (e.g. the Hospital Data Dictionary), split by page

Backends:
  * chroma - vector search with Chroma's default embedding model (needs a one-time model download)
  * bm25   - keyword search, fully offline; used automatically if Chroma is unavailable
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path

import yaml

from .. import config

STOPWORDS = set("""a an and are as at be by for from has have how in is it its of on or that the this to
was were what when where which who why will with does do i me my our we you your""".split())


@dataclass
class Chunk:
    chunk_id: str
    title: str
    section: str
    source_url: str
    text: str

    @property
    def citation(self) -> str:
        return f"{self.title} — {self.section}"


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def load_markdown(path: Path) -> list[Chunk]:
    raw = path.read_text(encoding="utf-8")
    meta, body = {}, raw
    if raw.startswith("---"):
        _, fm, body = raw.split("---", 2)
        meta = yaml.safe_load(fm) or {}
    title = meta.get("title", path.stem)
    url = meta.get("source_url", "")
    chunks = []
    for part in re.split(r"^## ", body, flags=re.M):
        part = part.strip()
        if not part:
            continue
        section, _, text = part.partition("\n")
        chunks.append(Chunk(f"{path.name}#{_slug(section)}", title, section.strip(), url, text.strip()))
    return chunks


def load_pdf(path: Path, url: str = "", title: str | None = None, size: int = 1500) -> list[Chunk]:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    chunks = []
    for i, page in enumerate(reader.pages, start=1):
        text = re.sub(r"\s+", " ", page.extract_text() or "").strip()
        if len(text) < 80:
            continue
        for j in range(0, len(text), size):
            piece = text[max(0, j - 150): j + size]  # small overlap between pieces
            chunks.append(Chunk(f"{path.name}#p{i}-{j // size}", title or path.stem, f"page {i}", url, piece))
    return chunks


@lru_cache
def corpus() -> tuple[Chunk, ...]:
    chunks: list[Chunk] = []
    for md in sorted(config.KNOWLEDGE_DIR.glob("*.md")):
        chunks.extend(load_markdown(md))
    docs = {d["file"]: d for d in config.datasets().get("documents", [])}
    for pdf in sorted(config.DOCS_DIR.glob("*.pdf")):
        d = docs.get(pdf.name, {})
        chunks.extend(load_pdf(pdf, d.get("url", ""), d.get("name")))
    return tuple(chunks)


def tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9_]+", text.lower()) if t not in STOPWORDS]


class BM25Retriever:
    name = "bm25"

    def __init__(self, chunks: tuple[Chunk, ...]):
        from rank_bm25 import BM25Okapi

        self.chunks = chunks
        self.bm25 = BM25Okapi([tokenize(f"{c.title} {c.section} {c.text}") for c in chunks])

    def search(self, query: str, k: int = 4) -> list[Chunk]:
        scores = self.bm25.get_scores(tokenize(query))
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        return [self.chunks[i] for i in ranked[:k] if scores[i] > 0]


class ChromaRetriever:
    name = "chroma"

    def __init__(self, chunks: tuple[Chunk, ...]):
        import chromadb

        self.chunks = {c.chunk_id: c for c in chunks}
        digest = hashlib.sha1(json.dumps([asdict(c) for c in chunks], sort_keys=True).encode()).hexdigest()[:12]
        client = chromadb.PersistentClient(path=str(config.DATA_DIR / "chroma"))
        name = f"cms_docs_{digest}"
        existing = {c.name if hasattr(c, "name") else c for c in client.list_collections()}
        self.col = client.get_or_create_collection(name, metadata={"hnsw:space": "cosine"})
        if name not in existing or self.col.count() != len(chunks):
            ids = list(self.chunks)
            for i in range(0, len(ids), 200):
                batch = ids[i:i + 200]
                self.col.upsert(ids=batch,
                                documents=[f"{self.chunks[x].section}. {self.chunks[x].text}" for x in batch])

    def search(self, query: str, k: int = 4) -> list[Chunk]:
        res = self.col.query(query_texts=[query], n_results=k)
        return [self.chunks[i] for i in res["ids"][0] if i in self.chunks]


@lru_cache
def get_retriever(backend: str | None = None):
    backend = (backend or config.env("RAG_BACKEND", "chroma")).lower()
    chunks = corpus()
    if backend == "chroma":
        try:
            return ChromaRetriever(chunks)
        except Exception as exc:  # missing package, or embedding model cannot download
            print(f"[rag] Chroma unavailable ({exc.__class__.__name__}: {exc}); falling back to BM25.")
    return BM25Retriever(chunks)
