# Mr. Sherlock — A Multimodal Framework for Investigative Intelligence

One authenticated website with two independent workspaces: the original fourteen-step investigation lifecycle (Portal A) and a read-only research dashboard (Portal B). The implementation is new; no Phase 1 project code was reused.

## Run the complete local profile (Windows)

1. Install Python 3.11, Node.js 22+, Ollama, FFmpeg (including FFprobe), and Tesseract OCR, with executables on PATH. No subscription is required. Run `Setup_Mr_Sherlock.bat`.
2. Download the local models: `.venv\Scripts\python.exe scripts\download_models.py`. Models are downloaded once, then inference uses the CPU. If unavailable, evidence-processing jobs record limitations rather than pretending to have performed analysis.
3. Run `Start_Mr_Sherlock.bat` and open `http://127.0.0.1:8000`. Create the first account using a password of at least twelve characters.
4. Register a case, supply incident context and questions, preserve genuine evidence, and complete each investigation stage in order. Review interpretations and candidate relationships against original source references. Export the report and case metadata before submission.

The local data directory is excluded from version control. Back it up, including SQLite and original evidence, while the service is stopped. The application is a final-year investigative-assistance tool, not a certified forensic acquisition or evidence-authentication system. Hashes check byte integrity against recorded digests; the audit chain is internally verifiable, not externally notarized.

## Portal B research archive

The source of the independent research dashboard is in `portal-b/site`. The complete private archive is provided separately in `MrSherlock_Portal_B_Research_Dashboard.zip`; extract its `site/archive`, `site/figures` and `site/research-data.json` into `portal-b/site/` (preserve the existing source). The complete archive stores unpublished manuscripts, frozen evaluations, diagnostics and previous research attempts. It is intentionally excluded from a public Git repository. A private deployment can use a separately approved archive directory via `SHERLOCK_RESEARCH_DIR`. Do not publish unpublished author information or data unless the appropriate permissions and redistribution terms are established. No absent research results are simulated.

The authenticated Research page also accepts the complete Portal B ZIP when no archive is installed. The importer checks path safety, file sizes, every catalogued SHA-256 digest and the required manuscript/figure paths; it imports only research data, not executable web scripts. Cloud imports are temporary on Render's free profile and may disappear after restart.

## Render deployment

Use a Render Blueprint with `render.yaml` or create a Docker web service connected to this GitHub repository. Supply `SHERLOCK_ADMIN_PASSWORD` as a secret environment variable (12+ characters); the username defaults to `investigator`. The service uses the free plan and renders both web workspaces under the same origin. No paid model or external AI provider is invoked. The free cloud profile intentionally disables local vision and speech inference; it supports bounded deterministic analysis and records missing capabilities. Render free storage is ephemeral and data can disappear on restart. Do not use this profile for actual sensitive cases. The full forensic inference path and persistent custody data belong on the laptop.

## Tests

`python -m pip install -r requirements-test.txt`; then from the repository root run `python -m pytest backend/tests -q`. `cd frontend && npm ci && npm run build`. The tests exercise authorization, reference validation, actual extraction, integrity and report generation using non-research software-test fixtures; they are not paper experiments or dataset results. Run live visual and audio accuracy checks on real authorized evidence before claiming measured accuracy. The portal does not assert that small-model output or semantic similarity is ground truth.

## Architecture

React + TypeScript + Vite frontend; FastAPI backend; SQLite-backed evidence queue, append-oriented custody logs and case isolation; bounded modality-specific extraction with local Ollama and Faster-Whisper; LangGraph examination routing in the local profile; NetworkX graph support; original evidence kept separately. Evidence queries return exact source excerpts, with an explicit insufficient-evidence response. Only investigator-approved findings may be marked verified, and only with an extracted observation reference. The research dashboard is independent of case state.
