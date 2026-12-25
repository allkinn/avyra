"""Journal evidence shared by Ideas, Literature and Proposal Studio."""
import re
from urllib.parse import urlparse

from fastapi import HTTPException

from litreview.sources import normalize_doi

BASE_COUNT = 3
TARGET = 20


def title_key(item):
    return re.sub(r"[\W_]+", "", item["title"].casefold())


def eligible(item):
    try:
        link = urlparse(item.get("open_access_pdf") or "")
        valid_link = link.scheme == "https" and link.hostname and not link.username
    except ValueError:
        return False
    return bool(valid_link and item.get("is_open_access") is True
                and not item.get("is_retracted") and item.get("oa_status") != "closed"
                and item.get("publication_type") == "article" and item.get("venue_type") == "journal"
                and item.get("title") and item.get("venue") and title_key(item)
                and re.fullmatch(r"10\.\d{4,9}/[^\s<>\"']+", item.get("doi") or ""))


def journals(papers):
    seen, titles = set(), set()
    revoked = {normalize_doi(p.get("doi")) for p in papers if p.get("is_retracted")}
    for paper in papers:
        doi = normalize_doi(paper.get("doi"))
        item = {**paper, "doi": doi}
        if doi in seen or doi in revoked or not eligible(item) or title_key(item) in titles:
            continue
        titles.add(title_key(item))
        seen.add(doi)
        yield {**item, "abstract": (item.get("abstract") or "")[:2500],
               "title": item["title"][:1000], "authors": (item.get("authors") or "")[:1500]}


def merge_sources(existing, papers, *, required=False):
    records = {p["doi"]: dict(p) for p in existing}
    titles = {title_key(p): p["doi"] for p in existing if p.get("title")}
    number = max((p["number"] for p in existing), default=0)
    for paper in papers:
        doi = paper["doi"]
        key = title_key(paper)
        if titles.get(key, doi) != doi or (doi not in records and len(records) >= 100):
            if required:
                raise HTTPException(409, "Periksa judul duplikat atau batas 100 artikel di Literatur sebelum memilih ide.")
            continue
        if doi not in records:
            number += 1
            records[doi] = {"number": number}
        titles[key] = doi
        records[doi].update(paper)
    return list(records.values())


def validate_selection(row, dois, *, draft=False):
    seeds = row.sections.get("_seeds")
    if not seeds:
        return
    if not set(seeds).issubset(dois) or len(dois) > TARGET or (draft and len(dois) != TARGET):
        raise HTTPException(422, "Draf memerlukan 3 artikel Ruang Ide dan 17 artikel tambahan. Sesuaikan di Literatur.")
    chosen = [s for s in row.sources if s["doi"] in dois]
    if not all(map(eligible, chosen)) or len({title_key(p) for p in chosen}) != len(dois):
        raise HTTPException(422, "Pilih artikel jurnal open access berbeda dengan tautan tersedia.")
