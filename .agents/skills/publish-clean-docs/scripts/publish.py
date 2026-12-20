#!/usr/bin/env python3
"""Build a developer-ready copy of a traceable design tree. Source is never modified.

usage: publish.py --src <sources dir> --out <published dir> [--folders 02-architecture 03-services 04-shared]
Exit 1 if any traceability marker survives (see LEAK). The report lists files needing the LLM polish pass.
"""
import argparse, re, shutil, subprocess, sys
from pathlib import Path

DROP_DIRS = {"archive", ".remember"}
DROP_NAMES = {".DS_Store"}
DROP_SUFFIX = ("-E", ".bak")
DROP_HEADINGS = re.compile(r"^#{1,6}\s*(?:[\d.]+\s*)?(traceab|change ?log|retired|history|audit|decision log|source references?)", re.I)
RENAME_HEADINGS = [(re.compile(r"^(#{1,6}\s*)(?:[\d.]+\s*)?Open questions\b", re.I), r"\1Open items")]
DROP_LINES = re.compile(r"^\s*(\*\*(Date|Status)\*\*|\*\*Reconciled|Reconciled\b)", re.I)

ID = r"(?:CHG|FM)-[A-Z]+-\d+|FM-Q-\d+|ADR-\d+|FLOW-\d+|UBS-AF-\d+"
IDRANGE = rf"(?:{ID})(?:\s*(?:…|\.\.\.|to|–|-|/|,|and)\s*(?:{ID}|\d{{2,3}}))*"
SUBS = [
    (re.compile(r"\[(?:Assumption|Evidence|Open)[^\]]*\]"), ""),                # evidence tags
    (re.compile(r"\[(?:T |PRD)[^\]]*\]"), ""),                                  # transcript / PRD pointers
    (re.compile(r"\[([^\]]+)\]\([^)]*(?:DESIGN_MAP|archive/|05-traceability|retired-items|scope-map|traceability-matrix)[^)]*\)"), r"\1"),  # links to dropped material
    (re.compile(rf"\b{IDRANGE}"), ""),                                          # work-item / ADR / flow IDs
    (re.compile(r"\bD\d{1,2}(?:\s*(?:,|to|–|-|and)\s*D?\d{1,2})*\b(?=[\s,;:)\]])"), ""),   # decision refs D25, D30 to D36
] 
TIDY = [  # markdown only: PlantUML needs its own () and spacing
    (re.compile(r"\(\s*[;,:]\s*"), "("),                                       # fragments left by removed IDs
    (re.compile(r"\s*[;,]\s*\)"), ")"),
    (re.compile(r"\((?:\s|,|;|:|/)+\)"), ""),                                   # emptied parens
    (re.compile(r"\[(?:\s|,|;|:)+\]"), ""),
    (re.compile(r"\s+([,;)])"), r"\1"),
    (re.compile(r"(?<=\S)[ ]{2,}"), " "),
]
LEAK = re.compile(rf"{ID}|DESIGN_MAP|05-traceability|traceability-matrix|\[(?:Assumption|Evidence)|\bReconciled\b|/archive/|\bD\d{{2}}\b", re.I)


def clean_text(s: str, tidy: bool = True) -> str:
    for rx, rep in SUBS + (TIDY if tidy else []):
        s = rx.sub(rep, s)
    return s


def drop_empty_columns(lines):
    """Remove table columns that are empty in every body row (ID columns emptied by stripping)."""
    out, i = [], 0
    while i < len(lines):
        if lines[i].lstrip().startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1]):
            j = i
            while j < len(lines) and lines[j].lstrip().startswith("|"):
                j += 1
            rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in lines[i:j]]
            body = rows[2:]
            keep = [c for c in range(len(rows[0])) if any(len(r) > c and r[c] for r in body) or not body]
            if len(keep) < len(rows[0]):
                rows = [[r[c] if c < len(r) else "" for c in keep] for r in rows]
            for r in rows:
                out.append("| " + " | ".join(r) + " |")
            out[-len(rows) + 1] = "|" + "|".join("---" for _ in keep) + "|"
            i = j
        else:
            out.append(lines[i]); i += 1
    return out


def clean_md(text: str, names: dict) -> str:
    for old, new in names.items():                     # rename links first: ID stripping would mangle FLOW-NN- names
        text = text.replace(old, new)
    lines, out, skip_level = text.split("\n"), [], None
    for ln in lines:
        m = re.match(r"^(#{1,6})\s", ln)
        if m and skip_level is not None and len(m.group(1)) <= skip_level:
            skip_level = None
        if skip_level is not None:
            continue
        if m and DROP_HEADINGS.match(ln):
            skip_level = len(m.group(1)); continue
        if DROP_LINES.match(ln):
            continue
        for rx, rep in RENAME_HEADINGS:
            ln = rx.sub(rep, ln)
        had_id = bool(LEAK.search(ln))
        new = clean_text(ln)
        if had_id and re.fullmatch(r"\s*(?:[-*]|\d+\.)?\s*[:.\-–—]*\s*", new):
            continue                                   # line was only an ID
        out.append(new.rstrip())
    out = drop_empty_columns(out)
    s = "\n".join(out)
    return re.sub(r"\n{3,}", "\n\n", s).strip() + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--folders", nargs="+", default=["02-architecture", "03-services", "04-shared"])
    a = ap.parse_args()
    src, out = Path(a.src), Path(a.out)
    if out.exists():
        shutil.rmtree(out)                             # published copy is throwaway
    files = [p for f in a.folders for p in (src / f).rglob("*") if p.is_file()
             and p.name not in DROP_NAMES and not p.name.endswith(DROP_SUFFIX) and not (set(p.parts) & DROP_DIRS)]
    rename = {}                                        # strip YYYYMMDD- prefix from file names
    for p in files:
        n = re.sub(r"^FLOW-(\d+)-", r"\1-", re.sub(r"^20\d{6}-", "", p.name))
        if n != p.name:
            rename[p.name] = n
    targets = [out / p.relative_to(src).with_name(rename.get(p.name, p.name)) for p in files]
    assert len(set(targets)) == len(targets), "name collision after date-prefix strip"
    for p, t in zip(files, targets):
        t.parent.mkdir(parents=True, exist_ok=True)
        if p.suffix in (".md", ".puml"):
            txt = p.read_text()
            t.write_text(clean_md(txt, rename) if p.suffix == ".md" else "\n".join(
                clean_text(l, False) for l in txt.split("\n") if not l.lstrip().startswith("'")).replace("\n\n\n", "\n\n"))
        else:
            shutil.copy2(p, t)
    def unwrap(t):                                     # links to unpublished material (01-requirements, domain, ...) -> plain text
        def f(m):
            tgt = m.group(2)
            ok = tgt.startswith(("http", "mailto", "#")) or (t.parent / tgt.split("#")[0]).resolve().exists()
            return m.group(0) if ok else m.group(1)
        return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", f, t.read_text())
    for t in targets:
        if t.suffix == ".md":
            t.write_text(unwrap(t))
    bad = [(t, len(LEAK.findall(t.read_text()))) for t in targets if t.suffix in (".md", ".puml") and LEAK.search(t.read_text())]
    puml = [t for t in targets if t.suffix == ".puml"]
    if puml and shutil.which("plantuml"):
        for t in puml:
            r = subprocess.run(["plantuml", "-checkonly", str(t)], capture_output=True, text=True)
            if r.returncode:
                print("PLANTUML FAIL", t, r.stderr.strip()[:200])
    print(f"published {len(targets)} files -> {out}; files still holding markers: {len(bad)}")
    for t, n in bad:
        print(f"  LEAK {n:4d} {t}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
