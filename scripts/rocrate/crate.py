"""Plain RO-Crate catalogue for one observation: what exists, how it was made, where it is kept.

No dependencies beyond the Python standard library, so it runs anywhere (calculon compute node).

    python crate.py build    <config.json> <outdir>     # scan, checksum, write the crate
    python crate.py relocate <outdir> <root> [<root>...] # find moved files by fingerprint, update the crate

The crate folder holds:
    ro-crate-metadata.json   RO-Crate 1.1 (JSON-LD): pieces, places, the run that made the maps
    ro-crate-preview.html    readable page for people who do not read JSON
    manifests/<piece>.tsv    every file of a piece: path inside the piece, size, fingerprint
    preview/                 small pictures copied from the run (no data)

Fingerprint: md5 of the whole file if it is under 2 GB, else "s<size>-h<md5 of the first 16 MB>".
That is enough to recognise a file after a move and stays cheap on multi-TB NAS folders.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import html
import json
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path

BIG = 2 * 1024**3
HEAD = 16 * 1024**2


def fingerprint(p: Path) -> str:
    size = p.stat().st_size
    h = hashlib.md5()
    with open(p, "rb") as f:
        if size < BIG:
            for chunk in iter(lambda: f.read(8 * 1024**2), b""):
                h.update(chunk)
            return h.hexdigest()
        h.update(f.read(HEAD))
    return f"s{size}-h{h.hexdigest()}"


def walk(root: Path) -> list[Path]:
    if root.is_file():
        return [root]
    return sorted(p for p in root.rglob("*") if p.is_file() and not p.is_symlink())


def human(n: int) -> str:
    for u in ("B", "kB", "MB", "GB", "TB"):
        if n < 1000 or u == "TB":
            return f"{n:.0f} {u}" if u == "B" else f"{n:.1f} {u}"
        n /= 1000
    return str(n)


def place_of(path: str, places: dict) -> str:
    best = max((k for k, v in places.items() if path.startswith(v["prefix"])), key=lambda k: len(places[k]["prefix"]), default=None)
    return best or "#place-unknown"


def git_info(repo: str) -> dict:
    def g(*a):
        return subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True).stdout.strip()
    return {"commit": g("rev-parse", "HEAD"), "parent": g("rev-parse", "HEAD~1"), "subject": g("log", "-1", "--format=%s"),
            "date": g("log", "-1", "--format=%ci"), "dirty": bool(g("status", "--porcelain", "--untracked-files=no"))}


# ---------------------------------------------------------------- build

def build(cfg_path: Path, out: Path) -> None:
    cfg = json.loads(cfg_path.read_text())
    out.mkdir(parents=True, exist_ok=True)
    (out / "manifests").mkdir(exist_ok=True)
    (out / "preview").mkdir(exist_ok=True)
    places = cfg["places"]
    graph: list[dict] = []
    parts = []
    for pc in cfg["pieces"]:
        root = Path(pc["path"])
        files = walk(root)
        rows, total = [], 0
        for f in files:
            s = f.stat().st_size
            total += s
            rows.append((str(f.relative_to(root)) if root.is_dir() else f.name, s, fingerprint(f)))
        man = out / "manifests" / f"{pc['id']}.tsv"
        with open(man, "w") as fh:
            fh.write("path\tbytes\tfingerprint\n")
            for r in rows:
                fh.write(f"{r[0]}\t{r[1]}\t{r[2]}\n")
        ent = {"@id": f"#{pc['id']}", "@type": "Dataset" if root.is_dir() else "File", "name": pc["name"],
               "description": pc.get("description", ""), "contentSize": total, "fileCount": len(rows),
               "contentLocation": [{"@id": place_of(str(root), places)}],
               "url": [f"file://{places[place_of(str(root), places)]['host']}{root}"],
               "subjectOf": {"@id": f"manifests/{pc['id']}.tsv"}}
        if "format" in pc:
            ent["encodingFormat"] = pc["format"]
        graph.append(ent)
        graph.append({"@id": f"manifests/{pc['id']}.tsv", "@type": "File", "name": f"File list of: {pc['name']}",
                      "encodingFormat": "text/tab-separated-values", "about": {"@id": f"#{pc['id']}"}})
        parts += [{"@id": f"#{pc['id']}"}, {"@id": f"manifests/{pc['id']}.tsv"}]
        print(f"{pc['id']}: {len(rows)} files, {human(total)}", flush=True)

    for pid, p in places.items():
        graph.append({"@id": pid, "@type": "Place", "name": p["name"], "description": p.get("description", "")})

    # pictures from the run (small, no data)
    pics = []
    for pic in cfg.get("pictures", []):
        src = Path(pic["path"])
        if src.exists():
            dst = out / "preview" / src.name
            shutil.copy2(src, dst)
            graph.append({"@id": f"preview/{src.name}", "@type": ["File", "ImageObject"], "name": pic["caption"],
                          "encodingFormat": "image/png", "about": {"@id": pic["about"]}})
            parts.append({"@id": f"preview/{src.name}"})
            pics.append((f"preview/{src.name}", pic["caption"]))

    # code and the run
    for sw in cfg["software"]:
        ent = {"@id": sw["id"], "@type": "SoftwareApplication", "name": sw["name"], "description": sw.get("description", "")}
        if sw.get("repo"):
            gi = git_info(sw["repo"])
            ent.update(version=gi["commit"], softwareVersion=gi["commit"][:9], dateModified=gi["date"])
            ent["description"] += f" Commit {gi['commit'][:9]} ({gi['subject']}), on top of {gi['parent'][:9]}." + (
                " Working tree had uncommitted changes." if gi["dirty"] else " No uncommitted changes.")
        for k in ("url", "version", "softwareVersion"):
            if k in sw:
                ent[k] = sw[k]
        graph.append(ent)
    for run in cfg["runs"]:
        cmd = Path(run["command_file"]).read_text().strip() if run.get("command_file") else run.get("command", "")
        ent = {"@id": run["id"], "@type": "CreateAction", "name": run["name"], "description": run.get("description", ""),
               "agent": {"@id": "#author"}, "instrument": [{"@id": i} for i in run["instrument"]],
               "object": [{"@id": i} for i in run["object"]], "result": [{"@id": i} for i in run["result"]],
               "command": cmd}
        for log in run.get("logs", []):
            lp = Path(log)
            if lp.exists():
                ent.setdefault("endTime", dt.datetime.fromtimestamp(lp.stat().st_mtime).isoformat(timespec="seconds"))
        if "startTime" in run:
            ent["startTime"] = run["startTime"]
        graph.append(ent)

    graph.append({"@id": "#author", "@type": "Person", "name": cfg["author"]})
    root = {"@id": "./", "@type": "Dataset", "name": cfg["name"], "description": cfg["description"],
            "datePublished": dt.date.today().isoformat(), "author": {"@id": "#author"},
            "license": cfg.get("license", "not yet decided"), "keywords": cfg.get("keywords", []),
            "hasPart": parts, "mentions": [{"@id": r["id"]} for r in cfg["runs"]],
            "dateModified": dt.datetime.now().isoformat(timespec="seconds"),
            "sdDatePublished": dt.datetime.now().isoformat(timespec="seconds")}
    meta = {"@id": "ro-crate-metadata.json", "@type": "CreativeWork",
            "conformsTo": {"@id": "https://w3id.org/ro/crate/1.1"}, "about": {"@id": "./"}}
    crate = {"@context": "https://w3id.org/ro/crate/1.1/context", "@graph": [meta, root] + graph}
    (out / "ro-crate-metadata.json").write_text(json.dumps(crate, indent=1, ensure_ascii=False))
    (out / "config.json").write_text(cfg_path.read_text())
    preview(out, cfg, pics)


# ---------------------------------------------------------------- relocate

def relocate(out: Path, roots: list[str]) -> None:
    crate = json.loads((out / "ro-crate-metadata.json").read_text())
    cfg = json.loads((out / "config.json").read_text())
    by_id = {e["@id"]: e for e in crate["@graph"]}
    report = []
    for pc in cfg["pieces"]:
        ent = by_id[f"#{pc['id']}"]
        old = Path(pc["path"])
        man = [l.split("\t") for l in (out / "manifests" / f"{pc['id']}.tsv").read_text().splitlines()[1:]]
        if old.exists() and all((old / m[0] if old.is_dir() else old).exists() for m in man):
            report.append((pc["id"], "in place", str(old)))
            continue
        # candidate roots: wherever the first file of the piece turns up with the same relative path
        rel0 = man[0][0]
        name0 = Path(rel0).name
        new_root, missing = None, len(man)
        for r in roots:
            for f in Path(r).rglob(name0):
                if not str(f).endswith("/" + rel0):
                    continue
                base = Path(str(f)[: -len(rel0)].rstrip("/"))
                bad = sum(1 for m in man if not ((base / m[0]).is_file() and (base / m[0]).stat().st_size == int(m[1])
                                                and fingerprint(base / m[0]) == m[2]))
                if bad < missing:
                    missing, new_root = bad, base
                if bad == 0:
                    break
            if missing == 0:
                break
        if missing:
            report.append((pc["id"], f"MISSING {missing} of {len(man)} files" + (f" (best match {new_root})" if new_root else ""), ""))
            continue
        if ent["@type"] == "File":
            new_root = new_root / rel0
        pc["path"] = str(new_root)
        pl = place_of(str(new_root), cfg["places"])
        ent["contentLocation"] = [{"@id": pl}]
        ent["url"] = [f"file://{cfg['places'][pl]['host']}{new_root}"]
        report.append((pc["id"], "moved", f"{old} -> {new_root}"))
    crate["@graph"][1]["dateModified"] = dt.datetime.now().isoformat(timespec="seconds")
    (out / "ro-crate-metadata.json").write_text(json.dumps(crate, indent=1, ensure_ascii=False))
    (out / "config.json").write_text(json.dumps(cfg, indent=1, ensure_ascii=False))
    pics = [(e["@id"], e["name"]) for e in crate["@graph"] if e["@id"].startswith("preview/")]
    preview(out, cfg, pics)
    for r in report:
        print("\t".join(r))


# ---------------------------------------------------------------- readable page

CSS = """body{background:#f3eee6;color:#1b1714;font:17px/1.5 "Avenir Next","Helvetica Neue",Helvetica,sans-serif;max-width:980px;margin:2rem auto;padding:0 1rem}
h1,h2{font-family:Palatino,"Times New Roman",serif;font-weight:500}h1{margin-bottom:.2rem}.mute{color:#6d655b}
table{border-collapse:collapse;width:100%;font-size:.9rem}td,th{border-bottom:1px solid #d4cbbd;padding:.35rem .5rem;text-align:left;vertical-align:top}
th{color:#6d655b;font-weight:600}code,pre{font-family:Menlo,monospace;font-size:.78rem}pre{white-space:pre-wrap;background:#eae3d6;padding:.6rem;border-radius:4px}
a{color:#8c3b1c}figure{margin:0}figure img{max-width:100%;border:1px solid #d4cbbd}.pics{display:grid;grid-template-columns:1fr 1fr;gap:1rem}"""


def preview(out: Path, cfg: dict, pics: list) -> None:
    crate = json.loads((out / "ro-crate-metadata.json").read_text())
    by_id = {e["@id"]: e for e in crate["@graph"]}
    root = by_id["./"]
    e = html.escape
    rows = []
    for pc in cfg["pieces"]:
        ent = by_id[f"#{pc['id']}"]
        pl = by_id[ent["contentLocation"][0]["@id"]]["name"]
        rows.append(f"<tr><td>{e(ent['name'])}</td><td>{e(pl)}<br><code>{e(pc['path'])}</code></td>"
                    f"<td>{human(ent['contentSize'])}</td><td>{ent['fileCount']}</td>"
                    f"<td><a href=\"manifests/{pc['id']}.tsv\">file list</a></td></tr>")
    runs = []
    for r in cfg["runs"]:
        ent = by_id[r["id"]]
        name = lambda i: e(by_id[i]["name"]) if i in by_id else e(i)
        sw = "".join(f"<li>{name(i)}: {e(by_id[i].get('description', ''))}</li>" for i in r["instrument"])
        runs.append(f"<h3>{e(ent['name'])}</h3><p>{e(ent.get('description', ''))}</p>"
                    f"<table><tr><th>Made from</th><td>{'<br>'.join(name(i) for i in r['object'])}</td></tr>"
                    f"<tr><th>Made</th><td>{'<br>'.join(name(i) for i in r['result'])}</td></tr>"
                    f"<tr><th>Finished</th><td>{e(ent.get('endTime', 'not recorded'))}</td></tr></table>"
                    f"<p><b>Code</b></p><ul>{sw}</ul><p><b>Exact command</b></p><pre>{e(ent['command'])}</pre>")
    gaps = "".join(f"<li>{e(g)}</li>" for g in cfg.get("gaps", []))
    made = lambda p: dt.datetime.fromtimestamp((out / p).stat().st_mtime).strftime("%Y-%m-%d %H:%M") if (out / p).exists() else "?"
    figs = "".join(f"<figure><img src=\"{e(p)}\" alt=\"\"><figcaption class=mute>{e(c)}. Made {made(p)}.</figcaption></figure>" for p, c in pics)
    back = cfg.get("back")
    back_html = f'<p><a href="{e(back["href"])}">&larr; {e(back["text"])}</a></p>' if back else ""
    page = f"""<!DOCTYPE html><html lang=en><head><meta charset=utf-8><title>{e(root['name'])}</title><style>{CSS}</style></head><body>
{back_html}<h1>{e(root['name'])}</h1><p class=mute>{e(cfg['author'])} · crate updated {e(root['dateModified'][:16].replace('T', ' '))} · licence: {e(root['license'])}</p>
<p>{e(root['description'])}</p>
{f'<div class=pics>{figs}</div>' if figs else ''}
<h2>What exists and where it is kept</h2>
<table><tr><th>Piece</th><th>Kept on</th><th>Size</th><th>Files</th><th></th></tr>{''.join(rows)}</table>
<p class=mute>Each file list gives every file with its size and fingerprint, so a copy can be checked and a moved file found again.</p>
<h2>How the maps were made</h2>{''.join(runs)}
{f'<h2>Not recorded</h2><ul>{gaps}</ul>' if gaps else ''}
<h2>How to get the data</h2><p>{e(cfg.get('access', ''))}</p>
<p class=mute>Machine-readable version: <a href="ro-crate-metadata.json">ro-crate-metadata.json</a> (RO-Crate 1.1).</p>
</body></html>"""
    (out / "ro-crate-preview.html").write_text(page)


if __name__ == "__main__":
    if sys.argv[1] == "build":
        build(Path(sys.argv[2]), Path(sys.argv[3]))
    elif sys.argv[1] == "relocate":
        relocate(Path(sys.argv[2]), sys.argv[3:])
    else:
        sys.exit(__doc__)
