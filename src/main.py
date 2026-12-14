#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
arXiv, PubMed (Europe PMC) & OpenAlex Scientific Paper, Citation & AI RAG Miner
Zero-browser concurrent scientific literature intelligence extractor with
citation velocity scoring, BibTeX generation, and MCP paper:// RAG chunks.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import hashlib
import math
import re
import xml.etree.ElementTree as ET
from typing import Any

import httpx
from apify import Actor

ARXIV_API = "https://export.arxiv.org/api/query"
EUROPE_PMC_API = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
OPENALEX_API = "https://api.openalex.org/works"


async def safe_charge(event_name: str, count: int = 1) -> int:
    if count <= 0:
        return 0
    try:
        fn = getattr(Actor, "charge", None)
        if callable(fn):
            await fn(event_name=event_name, count=count)
            return count
    except Exception as exc:
        Actor.log.debug(f"PPE charge fallback ({event_name} x{count}): {exc}")
    return 0


def compute_impact_score(pub_year: int, citations: int, has_pdf: bool, abstract_len: int) -> int:
    cur_year = dt.datetime.now(dt.timezone.utc).year
    age = max(1, cur_year - pub_year + 1)
    velocity = citations / age
    cite_pts = min(55.0, 14.0 * math.log1p(citations) + 6.0 * math.log1p(velocity))
    recency_pts = max(0.0, 25.0 - 4.0 * max(0, cur_year - pub_year))
    oa_pts = 10.0 if has_pdf else 3.0
    abs_pts = 10.0 if abstract_len >= 400 else (5.0 if abstract_len >= 120 else 0.0)
    return min(100, max(10, round(cite_pts + recency_pts + oa_pts + abs_pts)))


def make_bibtex(key: str, title: str, authors: list[str], year: int, venue: str, doi: str, url: str) -> str:
    auth_str = " and ".join(authors[:8]) if authors else "Unknown"
    clean_title = re.sub(r"[{}]", "", title)
    lines = [
        f"@article{{{key},",
        f"  title = {{{clean_title}}},",
        f"  author = {{{auth_str}}},",
        f"  year = {{{year}}},",
        f"  journal = {{{venue}}},",
    ]
    if doi:
        lines.append(f"  doi = {{{doi}}},")
    if url:
        lines.append(f"  url = {{{url}}}")
    lines.append("}")
    return "\n".join(lines)


async def fetch_arxiv(client: httpx.AsyncClient, query: str, limit: int, min_year: int) -> list[dict[str, Any]]:
    params = {
        "search_query": f"all:{query}",
        "start": 0,
        "max_results": limit,
        "sortBy": "relevance",
        "sortOrder": "descending",
    }
    try:
        resp = await client.get(ARXIV_API, params=params, timeout=20.0, follow_redirects=True)
        resp.raise_for_status()
        root = ET.fromstring(resp.text)
    except Exception as exc:
        Actor.log.warning(f"arXiv fetch warning for '{query}': {exc}")
        return []

    ns = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
    out: list[dict[str, Any]] = []
    for entry in root.findall("a:entry", ns):
        title = re.sub(r"\s+", " ", (entry.findtext("a:title", "", ns) or "")).strip()
        summary = re.sub(r"\s+", " ", (entry.findtext("a:summary", "", ns) or "")).strip()
        pub = (entry.findtext("a:published", "", ns) or "")[:10]
        year = int(pub[:4]) if pub[:4].isdigit() else dt.datetime.now(dt.timezone.utc).year
        if year < min_year or not title:
            continue
        id_url = (entry.findtext("a:id", "", ns) or "").strip()
        arxiv_id = id_url.rsplit("/", 1)[-1]
        pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf" if arxiv_id else ""
        doi = (entry.findtext("arxiv:doi", "", ns) or "").strip()
        authors = [
            (a.findtext("a:name", "", ns) or "").strip()
            for a in entry.findall("a:author", ns)
            if (a.findtext("a:name", "", ns) or "").strip()
        ]
        cats = [c.attrib.get("term", "") for c in entry.findall("a:category", ns) if c.attrib.get("term")]
        out.append({
            "sourceDb": "arXiv",
            "matchedQuery": query,
            "externalId": arxiv_id,
            "title": title,
            "authors": authors[:12],
            "publishedDate": pub,
            "publicationYear": year,
            "venue": f"arXiv ({cats[0]})" if cats else "arXiv Preprint",
            "doi": doi,
            "citationCount": 0,
            "pdfUrl": pdf_url,
            "paperUrl": id_url,
            "abstract": summary,
            "subjects": cats[:8],
        })
    return out


async def fetch_pubmed_epmc(client: httpx.AsyncClient, query: str, limit: int, min_year: int) -> list[dict[str, Any]]:
    params = {
        "query": f"({query}) AND (PUB_YEAR:[{min_year} TO 2030])",
        "format": "json",
        "pageSize": limit,
        "resultType": "core",
    }
    try:
        resp = await client.get(EUROPE_PMC_API, params=params, timeout=20.0)
        resp.raise_for_status()
        results = ((resp.json().get("resultList") or {}).get("result")) or []
    except Exception as exc:
        Actor.log.warning(f"PubMed/EuropePMC fetch warning for '{query}': {exc}")
        return []

    out: list[dict[str, Any]] = []
    for r in results:
        title = re.sub(r"\s+", " ", str(r.get("title") or "")).strip().rstrip(".")
        if not title:
            continue
        year_s = str(r.get("pubYear") or "")
        year = int(year_s) if year_s.isdigit() else min_year
        pub_date = str(r.get("firstPublicationDate") or f"{year}-01-01")
        abstract = re.sub(r"<[^>]+>", " ", str(r.get("abstractText") or ""))
        abstract = re.sub(r"\s+", " ", abstract).strip()
        pmid = str(r.get("pmid") or r.get("id") or "")
        pmcid = str(r.get("pmcid") or "")
        doi = str(r.get("doi") or "")
        cites = int(r.get("citedByCount") or 0)
        author_str = str(r.get("authorString") or "")
        authors = [a.strip() for a in author_str.split(",") if a.strip()][:12]
        pdf_url = f"https://europepmc.org/backend/ptpmcrender.fcgi?accid={pmcid}&blobtype=pdf" if pmcid else ""
        paper_url = f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid.isdigit() else f"https://doi.org/{doi}"
        journal = str(((r.get("journalInfo") or {}).get("journal") or {}).get("title") or "PubMed / Biomedical")
        out.append({
            "sourceDb": "PubMed",
            "matchedQuery": query,
            "externalId": pmid or doi,
            "title": title,
            "authors": authors,
            "publishedDate": pub_date,
            "publicationYear": year,
            "venue": journal,
            "doi": doi,
            "citationCount": cites,
            "pdfUrl": pdf_url,
            "paperUrl": paper_url,
            "abstract": abstract,
            "subjects": [journal],
        })
    return out


def reconstruct_openalex_abstract(inv_idx: dict[str, list[int]] | None) -> str:
    if not isinstance(inv_idx, dict) or not inv_idx:
        return ""
    pos_map: dict[int, str] = {}
    for word, positions in inv_idx.items():
        if isinstance(positions, list):
            for p in positions:
                if isinstance(p, int) and p < 2000:
                    pos_map[p] = word
    if not pos_map:
        return ""
    return " ".join(pos_map[k] for k in sorted(pos_map.keys()))


async def fetch_openalex(client: httpx.AsyncClient, query: str, limit: int, min_year: int) -> list[dict[str, Any]]:
    params = {
        "search": query,
        "filter": f"publication_year:>{min_year - 1}",
        "per-page": limit,
        "mailto": "ops@zeitgeist-analytics.org",
    }
    try:
        resp = await client.get(OPENALEX_API, params=params, timeout=20.0)
        resp.raise_for_status()
        results = resp.json().get("results") or []
    except Exception as exc:
        Actor.log.warning(f"OpenAlex fetch warning for '{query}': {exc}")
        return []

    out: list[dict[str, Any]] = []
    for w in results:
        title = re.sub(r"\s+", " ", str(w.get("display_name") or w.get("title") or "")).strip()
        if not title:
            continue
        year = int(w.get("publication_year") or min_year)
        pub_date = str(w.get("publication_date") or f"{year}-01-01")
        doi_raw = str(w.get("doi") or "")
        doi = doi_raw.replace("https://doi.org/", "").strip()
        cites = int(w.get("cited_by_count") or 0)
        oa = w.get("open_access") or {}
        pdf_url = str(oa.get("oa_url") or "")
        loc = w.get("primary_location") or {}
        src = loc.get("source") or {}
        venue = str(src.get("display_name") or "OpenAlex Indexed Venue")
        paper_url = str(loc.get("landing_page_url") or doi_raw or w.get("id") or "")
        authors = [
            str(((a.get("author") or {}).get("display_name")) or "").strip()
            for a in (w.get("authorships") or [])[:12]
            if ((a.get("author") or {}).get("display_name"))
        ]
        abstract = reconstruct_openalex_abstract(w.get("abstract_inverted_index"))
        concepts = [str(c.get("display_name")) for c in (w.get("concepts") or [])[:6] if c.get("display_name")]
        oa_id = str(w.get("id") or "").rsplit("/", 1)[-1]
        out.append({
            "sourceDb": "OpenAlex",
            "matchedQuery": query,
            "externalId": oa_id,
            "title": title,
            "authors": authors,
            "publishedDate": pub_date,
            "publicationYear": year,
            "venue": venue,
            "doi": doi,
            "citationCount": cites,
            "pdfUrl": pdf_url,
            "paperUrl": paper_url,
            "abstract": abstract,
            "subjects": concepts,
        })
    return out


async def main() -> None:
    async with Actor:
        inp = await Actor.get_input() or {}
        queries = [str(q).strip() for q in (inp.get("queries") or ["retrieval augmented generation benchmark"]) if str(q).strip()]
        sources = {str(s).strip().lower() for s in (inp.get("sources") or ["arxiv", "pubmed", "openalex"])}
        limit = max(1, min(50, int(inp.get("maxPapersPerSource", 5))))
        min_year = int(inp.get("minPublicationYear", 2023))

        headers = {"User-Agent": "Scientific-RAG-Miner/1.0 (mailto:ops@zeitgeist-analytics.org)"}
        tasks = []
        async with httpx.AsyncClient(headers=headers) as client:
            for q in queries:
                if "arxiv" in sources:
                    tasks.append(fetch_arxiv(client, q, limit, min_year))
                if "pubmed" in sources:
                    tasks.append(fetch_pubmed_epmc(client, q, limit, min_year))
                if "openalex" in sources:
                    tasks.append(fetch_openalex(client, q, limit, min_year))
            batches = await asyncio.gather(*tasks)

        dedup: dict[str, dict[str, Any]] = {}
        for batch in batches:
            for p in batch:
                norm_key = (p["doi"].lower().strip() if p["doi"] else re.sub(r"[^a-z0-9]+", "", p["title"].lower())[:80])
                existing = dedup.get(norm_key)
                if not existing or p["citationCount"] > existing["citationCount"] or (not existing["abstract"] and p["abstract"]):
                    if existing and existing["pdfUrl"] and not p["pdfUrl"]:
                        p["pdfUrl"] = existing["pdfUrl"]
                    dedup[norm_key] = p

        enriched: list[dict[str, Any]] = []
        bib_entries: list[str] = []

        for idx, p in enumerate(dedup.values(), start=1):
            score = compute_impact_score(
                p["publicationYear"], p["citationCount"], bool(p["pdfUrl"]), len(p["abstract"])
            )
            digest = hashlib.sha256(f"{p['sourceDb']}:{p['externalId']}:{p['title']}".encode("utf-8")).hexdigest()[:16]
            first_last = re.sub(r"[^a-zA-Z]", "", (p["authors"][0].split()[-1] if p["authors"] else "paper")).lower()
            bib_key = f"{first_last}{p['publicationYear']}_{digest[:5]}"
            bibtex = make_bibtex(bib_key, p["title"], p["authors"], p["publicationYear"], p["venue"], p["doi"], p["paperUrl"])
            bib_entries.append(bibtex)

            md_chunk = (
                f"### {p['title']} ({p['publicationYear']})\n"
                f"- **Source**: {p['sourceDb']} | **Venue**: {p['venue']} | **Citations**: {p['citationCount']}\n"
                f"- **Authors**: {', '.join(p['authors'][:8]) or 'N/A'}\n"
                f"- **DOI**: `{p['doi'] or 'N/A'}` | **Open-Access PDF**: {p['pdfUrl'] or 'N/A'}\n\n"
                f"{p['abstract'] or '_No abstract text indexed in metadata._'}"
            )
            enriched.append({
                "impactScore": score,
                **p,
                "chunkId": f"paper-{digest}",
                "mcpResourceUri": f"paper://{p['sourceDb'].lower()}/{p['externalId'] or digest}",
                "estimatedTokens": max(1, round(len(md_chunk) / 4)),
                "bibtex": bibtex,
                "markdownRagChunk": md_chunk,
            })

        enriched.sort(key=lambda x: (x["impactScore"], x["citationCount"]), reverse=True)

        if enriched:
            await Actor.push_data(enriched)

        c_papers = await safe_charge("paper-extracted-and-scored", len(enriched))
        c_chunks = await safe_charge("scientific-rag-chunk-emitted", len(enriched))

        review_lines = [
            "# Scientific & Biomedical Literature Intelligence Digest",
            f"_Queries: {', '.join(queries)} | Total Deduplicated Papers: {len(enriched)}_",
            "",
        ]
        for r in enriched[:25]:
            review_lines.append(
                f"## [{r['impactScore']}/100] {r['title']} ({r['publicationYear']})\n"
                f"- **Venue**: {r['venue']} (`{r['sourceDb']}`) | **Citations**: {r['citationCount']} | "
                f"[Paper Link]({r['paperUrl']})"
                + (f" | [PDF]({r['pdfUrl']})" if r["pdfUrl"] else "")
                + f"\n- **Authors**: {', '.join(r['authors'][:6])}\n"
                f"- **Abstract**: {r['abstract'][:450]}{'...' if len(r['abstract']) > 450 else ''}\n"
            )

        telemetry = {
            "generatedAtUtc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "queriesExecuted": len(queries),
            "papersExtracted": len(enriched),
            "ppeEventsCharged": {
                "paper-extracted-and-scored": c_papers,
                "scientific-rag-chunk-emitted": c_chunks,
            },
        }
        await Actor.set_value("LITERATURE_REVIEW.md", "\n".join(review_lines), content_type="text/markdown; charset=utf-8")
        await Actor.set_value("REFERENCES.bib", "\n\n".join(bib_entries), content_type="text/plain; charset=utf-8")
        await Actor.set_value("BILLING_TELEMETRY.json", telemetry)
        Actor.log.info(f"Extracted and deduplicated {len(enriched)} scientific papers across {len(queries)} query/queries.")
