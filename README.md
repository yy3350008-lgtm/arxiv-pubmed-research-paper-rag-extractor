# arXiv, PubMed & OpenAlex Research Paper Scraper

Query **arXiv, PubMed / Europe PMC, and OpenAlex** concurrently in one unified schema — returning **DOI-deduplicated peer-reviewed & preprint papers, citation counts, open-access PDF links, `@article` BibTeX entries, and vector-ready Markdown RAG / MCP chunks** at **$3.00 per 1,000 papers** (`+$1.00/1K` Markdown RAG chunks) (**zero headless browser**).

> **Free Tier & Zero-Key Local CLI**: Apify's **$5.00/mo free Starter credit** extracts **1,660+ peer-reviewed papers/month** across arXiv, PubMed/Europe PMC, and OpenAlex (the 1-Click test costs **~$0.015**). Query single topics locally via `uvx sec-edgar-arxiv-rag-mcp`, or run concurrent multi-database literature reviews here.

> **Zero-Config 1-Click Test**: Click **Start** with the default AI & biomedical search queries to mine arXiv, PubMed, and OpenAlex simultaneously, rank papers by citation impact (`0–100`), and export BibTeX + RAG chunks in under 6 seconds.

## Real Output Sample (Dataset Row + Preview Table)

| Impact (0-100) | Database | Published | Paper Title | Citations | DOI | Open-Access PDF | Est. Tokens |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `95` | `OpenAlex` | `2024-05-12` | Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks | `4,820` | `10.48550/arXiv.2005.11401` | `https://arxiv.org/pdf/2005.11401.pdf` | `340` |
| `88` | `PubMed` | `2025-09-18` | Deep Learning Virtual Staining of Steatotic Liver Histopathology | `64` | `10.1038/s41591-025-03112-x` | `https://europepmc.org/articles/PMC11428910?pdf=render` | `295` |

```json
{
  "impactScore": 95,
  "sourceDb": "OpenAlex",
  "publishedDate": "2024-05-12",
  "publicationYear": 2024,
  "title": "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks",
  "authors": ["Patrick Lewis", "Ethan Perez", "Aleksandra Piktus", "Douwe Kiela"],
  "venue": "Advances in Neural Information Processing Systems (NeurIPS)",
  "citationCount": 4820,
  "doi": "10.48550/arXiv.2005.11401",
  "pdfUrl": "https://arxiv.org/pdf/2005.11401.pdf",
  "paperUrl": "https://arxiv.org/abs/2005.11401",
  "chunkId": "paper-9c41e08a2f1b",
  "mcpResourceUri": "paper://openalex/W3035268912",
  "estimatedTokens": 340,
  "bibtex": "@article{lewis2024retrieval,\n  title={Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks},\n  author={Patrick Lewis and Ethan Perez},\n  year={2024}\n}",
  "markdownRagChunk": "### Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks (2024)\n- **Source**: OpenAlex | **Citations**: 4820\nLarge pre-trained language models have been shown to store factual knowledge in their parameters..."
}
```

## What It Extracts Per Paper
1. **Cross-Database Concurrent Search & DOI Deduplication**: Searches arXiv (CS/Math/Quant-Fin/Physics), PubMed & Europe PMC (Biomedical/Clinical), and OpenAlex (250M+ scholarly works) simultaneously and merges duplicate DOIs/titles.
2. **Citation Velocity & Impact Scoring**: Captures citation count, publication year/date, venue/journal, authors, institutional affiliations, and an impact-weighted relevance score.
3. **Open-Access PDF & BibTeX Generation**: Resolves direct open-access PDF URLs alongside clean `@article` BibTeX entries for instant academic or enterprise report citation.
4. **Deterministic RAG & MCP Chunks**: Emits structured Markdown chunks with `sha256VectorId`, `estimatedTokens`, and `paper://<source>/<id>` MCP URIs.

## Typical Use Cases
- **AI Literature Review & Deep-Research Agents**: Equip Claude, GPT, Gemini, Cursor, or LangGraph research agents with grounded citations and real DOIs instead of hallucinated references.
- **Biotech, Pharma & Quant R&D Monitoring**: Schedule weekly digests on new clinical trials, pathology/imaging methods, or quantitative finance preprints.
- **Enterprise Scientific RAG Pipelines**: Build domain-specific vector databases over peer-reviewed abstracts and open-access links in minutes.

## Transparent Pay-Per-Event (PPE) Pricing

| Event | Unit Price | Per 1,000 Units | When Charged |
| --- | --- | --- | --- |
| `paper-extracted-and-scored` | `$0.003` | `$3.00` | Per scientific paper resolved with abstract, DOI, citations, OA PDF & BibTeX |
| `scientific-rag-chunk-emitted` | `$0.001` | `$1.00` | Per vector-ready Markdown RAG chunk emitted with SHA-256 ID & `paper://` MCP URI |

Platform compute is included, and every run strictly honors your Apify `Maximum cost per run` cap.

## Quick Start: API & MCP Agent Integration

### 1. Call via Python (`apify-client`)
```python
from apify_client import ApifyClient

client = ApifyClient("YOUR_APIFY_API_TOKEN")
run = client.actor("ponderable_zeitgeist/arxiv-pubmed-research-paper-rag-extractor").call(run_input={
    "queries": [
        "retrieval augmented generation benchmark",
        "tabular deep learning ensemble"
    ],
    "sources": ["arxiv", "pubmed", "openalex"],
    "maxPapersPerSource": 5,
    "minPublicationYear": 2023
})

for paper in client.dataset(run["defaultDatasetId"]).iterate_items():
    print(paper["publicationYear"], paper["citationCount"], paper["title"])
```

### 2. Connect directly to Claude Desktop, Cursor, or Windsurf via Apify MCP
```json
{
  "mcpServers": {
    "scientific-paper-rag": {
      "url": "https://mcp.apify.com/sse?actors=ponderable_zeitgeist/arxiv-pubmed-research-paper-rag-extractor",
      "headers": {
        "Authorization": "Bearer YOUR_APIFY_API_TOKEN"
      }
    }
  }
}
```

### 1-Command Claude Code CLI Setup
```bash
claude mcp add --transport sse apify-arxiv-pubmed-research-paper-rag-extractor "https://mcp.apify.com/sse?actors=ponderable_zeitgeist/arxiv-pubmed-research-paper-rag-extractor" --header "Authorization: Bearer YOUR_APIFY_API_TOKEN"
```
