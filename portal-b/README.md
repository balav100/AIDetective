# Mr. Sherlock — Portal B: Research archive

This independent, read-only research dashboard works offline. It does not require Portal A, an LLM, Node.js, a database server, credentials, or paid services. Portal A remains a separate React/FastAPI implementation. This standalone research module uses browser-native HTML, CSS and JavaScript with a Python standard-library local server to avoid another build process and reduce CPU/RAM consumption.

## Run on Windows

1. Extract the complete ZIP into a directory of your choice.
2. Double-click `Start_Portal_B.bat` (requires Python 3, already part of the main project's stack).
3. Open `http://127.0.0.1:8071/` in your browser. Keep the terminal window open while using the dashboard.
4. Press Ctrl+C in the terminal to stop it.

Alternatively run `python serve.py --port 8071`. The server binds only to the loopback address. This is a private local dashboard, not a hardened multi-user web server; do not publish the archive without checking dataset redistribution permissions and private research material.

## Research contents

- Latest compact manuscript and earlier versions, searchable research library, chronological research directions (GUIDE/CMUL, PDF/LBR, ELF, guarded ranking, family transfer and CCEG).
- Exact original reserved metrics and downloadable frozen prediction files; no new inference or data synthesis.
- Fourteen original diagnostic figures with captions, provenance and PNG/SVG downloads.
- Original literature reviews, protocols, notebooks, cohort data, verification records, limitations, and preserved reproduction packages.
- Data generation (`build_catalog.py`) reads frozen artifacts, validates their original checksums, copies the files without editing them, and generates `site/research-data.json`. The full original workspace is needed only to rebuild the catalog; it is not needed to run the packaged site.

An audit PASS is not a claim of algorithm superiority. The reserved CCEG comparison is negative relative to the locked comparator and strongest observed baseline. Earlier negative and interrupted research stages are preserved separately.
