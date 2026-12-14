# arXiv, PubMed & OpenAlex Scientific Paper, Citation & AI RAG Miner

Zero-browser **scientific & biomedical literature intelligence miner** across **arXiv**, **PubMed (Europe PMC)**, and **OpenAlex** with deduplication, 0–100 citation velocity impact scoring, open-access PDF links, ready-to-cite BibTeX (`REFERENCES.bib`), and vector-ready Markdown / MCP (`paper://`) RAG chunks.

## Highlights

- **3 Major Open Databases Concurrently**: Queries arXiv, PubMed / Europe PMC, and OpenAlex in parallel via `httpx` + `asyncio.gather`.
- **Cross-Database DOI & Title Deduplication**: Merges duplicate preprints and published journal versions while retaining the highest citation count and open-access PDF URL.
- **Vector RAG & Academic Exports**: Emits SHA-256 deterministic `chunkId`, `paper://` MCP URIs, `LITERATURE_REVIEW.md`, and `REFERENCES.bib`.
