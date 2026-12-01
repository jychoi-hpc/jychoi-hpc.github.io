#!/usr/bin/env python3
"""Regenerate _data/papers.yml from the resume's BibTeX files.

Usage:
    python3 tools/bib2yaml.py /path/to/resume-jongchoi

Reads jongchoi-journal.bib and jongchoi-conference.bib and overwrites
_data/papers.yml. The home page's selection lives in
_data/selected_papers.yml (a list of BibTeX keys) and is not touched.
"""
import json
import re
import sys
from pathlib import Path

SOURCES = [("jongchoi-journal.bib", "journal"), ("jongchoi-conference.bib", "conference")]

# Every spelling of the site owner's name is shown as OWNER so it can be bolded.
OWNER = "Jong Youl Choi"
OWNER_FIRST_NAMES = {"j", "jy", "jong", "jong y", "jong youl", "jong-youl"}

ACCENTS = {
    "\\'e": "é", "\\`a": "à", "\\`e": "è", "\\'a": "á", "\\'o": "ó", "\\'i": "í",
    '\\"o': "ö", '\\"u': "ü", '\\"a': "ä", "\\~n": "ñ", "\\c c": "ç",
}


# Venue spellings that differ between entries, mapped to one form.
VENUE_FIXES = {
    "ABSTRACTS OF PAPERS OF THE AMERICAN CHEMICAL SOCIETY": "Abstracts of Papers of the American Chemical Society",
    "ACM Transactions on Storage (TOS)": "ACM Transactions on Storage",
    "International Journal of High Performance Computing Applications": "The International Journal of High Performance Computing Applications",
    "Supercomputing frontiers and innovations": "Supercomputing Frontiers and Innovations",
    "Grid Computing Environments Workshop, 2008. GCE'08": "Grid Computing Environments Workshop (GCE'08)",
    "Scientific Data Summit (NYSDS), 2016 New York": "New York Scientific Data Summit (NYSDS)",
    "Proc. of 5rd International Workshop on Big Data Analytics: Challenges and Opportunities (BDAC-14)": "5th International Workshop on Big Data Analytics: Challenges and Opportunities (BDAC-14)",
    "5th International Workshop on Big Data Analytics: Challenges, and Opportunities (BDAC-14)": "5th International Workshop on Big Data Analytics: Challenges and Opportunities (BDAC-14)",
    "VisGap@ EuroVis": "VisGap @ EuroVis",
    "Neural Compression: From Information Theory to Applications–Workshop@ ICLR 2021": "Neural Compression: From Information Theory to Applications, Workshop @ ICLR 2021",
    "Proceedings of the International Conference for High Performance Computing, Networking, Storage and Analysis": "SC25: International Conference for High Performance Computing, Networking, Storage and Analysis",
}

# Titles whose capitalisation differs from the rest of the site, by BibTeX key.
TITLE_FIXES = {
    "wang2024orbit": "ORBIT: Oak Ridge Base Foundation Model for Earth System Predictability",
}


def clean_venue(venue):
    """Drop the year (shown separately) and un-invert 'Topic, 2017 IEEE Conference on'."""
    venue = VENUE_FIXES.get(venue, venue)
    if venue.endswith(" on") and ", " in venue:
        topic, kind = venue.rsplit(", ", 1)
        kind = re.sub(r"^(\S*\d\S*\. )+", "", kind)
        venue = f"{kind} {topic}"
    return re.sub(r"^(19|20)\d\d ", "", venue)


def parse_entries(text):
    """Yield (type, key, fields) for each entry, matching braces by hand."""
    pos = 0
    while True:
        m = re.compile(r"@(\w+)\s*\{\s*([^,\s]+)\s*,").search(text, pos)
        if not m:
            return
        kind, key = m.group(1).lower(), m.group(2)
        i, fields = m.end(), {}
        while True:
            fm = re.compile(r"\s*([\w-]+)\s*=\s*").match(text, i)
            if not fm:
                break
            name, i = fm.group(1).lower(), fm.end()
            if text[i] == "{":
                depth, j = 0, i
                while True:
                    if text[j] == "{":
                        depth += 1
                    elif text[j] == "}":
                        depth -= 1
                        if depth == 0:
                            break
                    j += 1
                value, i = text[i + 1:j], j + 1
            elif text[i] == '"':
                j = text.index('"', i + 1)
                value, i = text[i + 1:j], j + 1
            else:
                vm = re.compile(r"[^,}\s]+").match(text, i)
                value, i = vm.group(0), vm.end()
            fields[name] = value
            cm = re.compile(r"\s*,").match(text, i)
            if cm:
                i = cm.end()
        pos = i
        if kind not in ("comment", "string", "preamble"):
            yield kind, key, fields


def clean(value):
    for tex, char in ACCENTS.items():
        value = value.replace("{" + tex + "}", char).replace(tex, char)
    value = value.replace("$\\backslash$", "").replace("$\\$", "")
    value = value.replace("\\&", "&").replace("\\%", "%").replace("\\_", "_")
    value = value.replace("---", "—").replace("--", "–").replace("~", " ")
    value = re.sub(r"[{}]", "", value)
    return re.sub(r"\s+", " ", value).strip()


def format_author(raw):
    name = clean(raw)
    if name.lower() == "others":
        return "et al."
    if "," in name:
        last, first = [part.strip() for part in name.split(",", 1)]
    else:
        parts = name.split()
        last, first = parts[-1], " ".join(parts[:-1])
    first = re.sub(r"\b([A-Z])\.\s*", r"\1", first)  # "M.E." and "M. E." become "ME"
    if last == "Choi" and first.replace(".", "").strip().lower() in OWNER_FIRST_NAMES:
        return OWNER
    return f"{first} {last}".strip()


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    resume = Path(sys.argv[1])
    papers = []
    for filename, kind in SOURCES:
        text = (resume / filename).read_text(encoding="utf-8")
        for _, key, f in parse_entries(text):
            authors = [format_author(a) for a in re.split(r"\s+and\s+", f.get("author", ""))]
            links = {}
            doi = clean(f.get("doi", ""))
            url = clean(f.get("url", ""))
            if doi:
                links["DOI"] = "https://doi.org/" + re.sub(r"^https?://(dx\.)?doi\.org/", "", doi)
            if url and "doi.org" not in url:
                links["Link"] = url
            elif url and not doi:
                links["DOI"] = url
            venue = clean_venue(clean(f.get("journal") or f.get("booktitle") or ""))
            arxiv = re.search(r"arXiv:(\d{4}\.\d{4,5})", venue)
            if arxiv:
                links["arXiv"] = "https://arxiv.org/abs/" + arxiv.group(1)
            papers.append({
                "key": key,
                "type": kind,
                "title": TITLE_FIXES.get(key, clean(f.get("title", "")).rstrip(".")),
                "authors": ", ".join(authors).replace(", et al.", " et al."),
                "venue": venue,
                "year": int(clean(f.get("year", "0")) or 0),
                "links": links,
            })

    papers.sort(key=lambda p: (-p["year"], p["type"] != "journal", p["title"].lower()))

    out = ["# Generated by tools/bib2yaml.py from the resume's BibTeX files. Do not edit by hand.", ""]
    for p in papers:
        out.append(f"- key: {json.dumps(p['key'])}")
        for field in ("type", "title", "authors", "venue"):
            out.append(f"  {field}: {json.dumps(p[field], ensure_ascii=False)}")
        out.append(f"  year: {p['year']}")
        if p["links"]:
            out.append("  links:")
            for label, href in p["links"].items():
                out.append(f"    {label}: {json.dumps(href)}")
        out.append("")

    target = Path(__file__).resolve().parent.parent / "_data" / "papers.yml"
    target.write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote {len(papers)} papers to {target}")


if __name__ == "__main__":
    main()
