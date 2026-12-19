"""Build a local research dashboard from the preserved research deliverables.

No models, datasets, scores or predictions are generated or changed here.
Run from the original research workspace before distributing the dashboard.
"""
from pathlib import Path
import csv
import hashlib
import json
import shutil
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SITE = HERE / "site"
RELEASE = ROOT / "work/LBR/feasibility_final_release"
FIGURES = ROOT / "work/LBR/figure_release/figures"


def sha(path):
    return hashlib.file_digest(path.open("rb"), "sha256").hexdigest()


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def load_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def unique(name):
    matches = list(RELEASE.rglob(name))
    if len(matches) != 1:
        raise ValueError(f"Expected one source for {name}: {matches}")
    return matches[0]


def phase(name):
    n = name.lower()
    if n.startswith("cmul"): return "GUIDE / CMUL"
    if n.startswith("lbr_v2"): return "PDF / LBR"
    if any(s in n for s in ("elf", "source_provenance", "guarded_ap", "shared_mask")): return "ELF / temporal ranking"
    if any(s in n for s in ("cceg", "cfce", "fcrg", "memmal", "corrective_feasibility")): return "Memory forensics / CCEG"
    return "Cross-stage research"


def kind(path):
    n, ext = path.name.lower(), path.suffix.lower()
    if ext == ".pdf" or "manuscript" in n: return "Manuscripts"
    if "novelty" in n or "literature" in n: return "Literature and novelty"
    if ext == ".ipynb" or ext in (".py", ".ps1"): return "Code and notebooks"
    if "protocol" in n or "plan" in n: return "Protocols and methods"
    if "audit" in n or "verification" in n or "sha256" in n or "validation" in n: return "Audits and verification"
    if ext == ".zip": return "Archives and datasets"
    if ext in (".csv", ".gz", ".json"): return "Data and results"
    return "Research documentation"


def copy_file(src, rel, catalog=None):
    target = SITE / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, target)
    if catalog is not None:
        catalog.append({"name": src.name, "path": quote(rel.as_posix(), safe="/"), "bytes": src.stat().st_size,
                        "sha256": sha(src), "phase": phase(src.name), "kind": kind(src), "extension": src.suffix.lower()})


def main():
    manifest = RELEASE / "SHA256SUMS.txt"
    checked = 0
    for line in manifest.read_text(encoding="utf-8-sig").splitlines():
        digest, name = line.split("  ", 1)
        if sha(RELEASE / name) != digest:
            raise ValueError(f"Frozen artifact checksum mismatch: {name}")
        checked += 1
    catalog = []
    for path in sorted((ROOT / "outputs").iterdir()):
        if path.is_file(): copy_file(path, Path("archive/deliverables") / path.name, catalog)
    for path in sorted(RELEASE.rglob("*")):
        if path.is_file(): copy_file(path, Path("archive/final-release") / path.relative_to(RELEASE), catalog)
    provenance = load_csv(FIGURES / "Figure_Provenance.csv")
    for row in provenance:
        stem = row["figure"]
        for ext in (".png", ".svg"):
            copy_file(FIGURES / (stem + ext), Path("figures") / (stem + ext))
        row["png"] = f"figures/{stem}.png"
        row["svg"] = f"figures/{stem}.svg"
    for name in ("Figure_Captions.md", "Figure_Provenance.csv"):
        copy_file(FIGURES / name, Path("archive/figure-methods") / name, catalog)
    for name in ("FIGURE_README.md", "Plot_Environment.txt", "plot_research.py", "package_figures.py", "PortalB_CCEG_Illustrated_Manuscript.md"):
        copy_file(FIGURES.parent / name, Path("archive/figure-methods") / name, catalog)
    metrics = load_csv(unique("CCEG_Metrics.csv"))
    assert all(r["stage"] == "reserved_confirmation" for r in metrics)
    assert len(metrics) == len({r["method"] for r in metrics})
    for r in metrics:
        for key in ("family_macro_recall", "macro_f1", "accuracy", "log_loss", "brier_multiclass"):
            r[key] = float(r[key])
        r["parents"] = int(r["parents"])
    audit = {k: load_json(unique(f"{k}_Independent_Verification.json")) for k in ("CFCE", "FCRG", "CCEG")}
    assert all(v["status"] == "PASS" for v in audit.values())
    candidate = next(r for r in metrics if r["method"] == audit["CCEG"]["candidate"])
    control = next(r for r in metrics if r["method"] == audit["CCEG"]["selected_control"])
    assert abs(candidate["family_macro_recall"] - control["family_macro_recall"] - audit["CCEG"]["difference"]) < 1e-12
    cohort = load_json(unique("MemMal_Cohort_Audit.json"))
    assert cohort["reserved_source_ids"] == candidate["parents"]
    data = {"catalog": catalog, "figures": provenance, "metrics": metrics, "audit": audit,
            "cohort": cohort, "checksum_count": checked,
            "paper": "archive/deliverables/Mr_Sherlock_CCEG_Compact_Paper.pdf",
            "paper_source": "archive/deliverables/Mr_Sherlock_CCEG_Compact_Manuscript.md"}
    (SITE / "research-data.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Catalog built: {len(catalog)} files, {len(provenance)} figures, {len(metrics)} reserved methods, {checked} final-release checksums verified.")


if __name__ == "__main__":
    main()
