import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowUpRight,
  LayoutDashboard,
  Eye,
  EyeOff,
  Maximize,
  Minus,
  ArrowLeft,
  ArrowRight,
  Archive,
  BookOpen,
  Check,
  ChevronDown,
  ChevronRight,
  Clock3,
  Database,
  Download,
  FileText,
  Fingerprint,
  FolderOpen,
  GitBranch,
  HelpCircle,
  Layers,
  LogOut,
  Plus,
  RefreshCw,
  Search,
  Shield,
  Upload,
  Workflow,
  X,
} from "lucide-react";
import cytoscape from "cytoscape";
import { AnalysisTools } from "./AnalysisTools";
import "./style.css";

const steps = [
  "Receive the Case",
  "Understand the Incident",
  "Define Investigation Questions",
  "Develop Possible Hypotheses",
  "Identify Potential Evidence Sources",
  "Collect and Preserve Evidence",
  "Examine the Evidence",
  "Connect and Correlate Evidence",
  "Identify Contradictions and Inconsistencies",
  "Verify the Findings",
  "Reconstruct the Sequence of Events",
  "Identify Missing Information and Investigate Further",
  "Prepare the Investigation Report",
  "Present the Findings and Submit the Report",
];
const descriptions = [
  "Register the investigation and preserve its original incident description.",
  "Record investigator-provided context separately from extracted evidence.",
  "Define the questions that this investigation must answer.",
  "Keep possible explanations provisional and record what supports or challenges them.",
  "Document expected evidence sources, including unavailable sources.",
  "Upload original artifacts and preserve their identity and integrity.",
  "Examine each uploaded artifact. Review extracted observations and AI interpretations separately.",
  "Explore evidence relationships. A candidate match is not proof of identity or causation.",
  "Review conflicting records and keep unresolved discrepancies visible.",
  "Record human-reviewed findings linked to original observations.",
  "Explore recorded timestamps without inventing event times or ordering.",
  "Record missing information and additional examination requirements.",
  "Prepare the report from stored evidence, records, observations and findings.",
  "Review the investigation, document limitations and submit the investigator-approved report.",
];
const entryFor: Record<number, string> = {
  2: "incident",
  3: "question",
  4: "hypothesis",
  5: "source",
  10: "finding",
  12: "gap",
  13: "report_note",
  14: "review",
};
const entryLabel: Record<string, string> = {
  incident: "Incident context",
  question: "Investigation question",
  hypothesis: "Provisional hypothesis",
  source: "Potential evidence source",
  finding: "Investigator finding",
  gap: "Unresolved information / action",
  report_note: "Report preparation note",
  review: "Final review and approval",
  what_if: "Hypothetical scenario",
};
const cls = (x: string) => x.replace(/[^a-z0-9]/gi, "-").toLowerCase();
const human = (x: string) => x.replaceAll("_", " ");
const time = (x: string) =>
  new Date(x).toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
const size = (n: number) =>
  n > 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.ceil(n / 1024)} KB`;
async function api(path: string, opts: RequestInit = {}) {
  const headers = new Headers(opts.headers);
  if (opts.body && !(opts.body instanceof FormData))
    headers.set("Content-Type", "application/json");
  const r = await fetch("/api" + path, {
    ...opts,
    headers,
    credentials: "same-origin",
  });
  if (!r.ok) {
    let message = `HTTP ${r.status}`;
    try {
      const d = await r.json();
      message =
        typeof d.detail === "string"
          ? d.detail
          : JSON.stringify(d.detail || message);
    } catch {}
    throw new Error(message);
  }
  return r.json();
}
const post = (path: string, body?: any) =>
  api(path, {
    method: "POST",
    body: body instanceof FormData ? body : JSON.stringify(body ?? {}),
  });
function Mark() {
  return (
    <span className="brand-mark">
      <Fingerprint size={23} strokeWidth={1.7} />
    </span>
  );
}
function Pill({ value }: { value: string }) {
  return <span className={`pill ${cls(value)}`}>{human(value)}</span>;
}
function Empty({ children }: { children: React.ReactNode }) {
  return <div className="empty">{children}</div>;
}
function Button({
  children,
  onClick,
  kind = "solid",
  disabled = false,
  type = "button",
}: {
  children: React.ReactNode;
  onClick?: () => void;
  kind?: string;
  disabled?: boolean;
  type?: "button" | "submit";
}) {
  return (
    <button
      type={type}
      className={`btn ${kind}`}
      onClick={onClick}
      disabled={disabled}
    >
      {children}
    </button>
  );
}

function App() {
  const [session, setSession] = useState<any>(null),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [visiblePassword, setVisiblePassword] = useState(false),
    [command, setCommand] = useState(false),
    [commandQuery, setCommandQuery] = useState(""),
    [screen, setScreen] = useState(location.hash.slice(1) || "home"),
    [cases, setCases] = useState<any[]>([]),
    [caseId, setCaseId] = useState(
      sessionStorage.getItem("sherlock_case") || "",
    );
  useEffect(() => {
    api("/auth/status")
      .then(setSession)
      .catch((e) => setError(e.message));
    const listener = () => setScreen(location.hash.slice(1) || "home");
    addEventListener("hashchange", listener);
    return () => removeEventListener("hashchange", listener);
  }, []);
  const commandRef = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const listener = (e: KeyboardEvent) => {
      if (session?.user && (e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault(); setCommand(v => !v);
      }
    };
    window.addEventListener("keydown", listener);
    return () => window.removeEventListener("keydown", listener);
  }, [session?.user]);
  useEffect(() => {
    const dialog = commandRef.current;
    if (command && dialog && !dialog.open) dialog.showModal();
    else if (!command && dialog?.open) dialog.close();
  }, [command]);
  const nav = (s: string) => {
    setCommand(false); setCommandQuery("");
    location.hash = s;
    setScreen(s);
  };
  useEffect(() => {
    if (caseId) sessionStorage.setItem("sherlock_case", caseId);
    else sessionStorage.removeItem("sherlock_case");
  }, [caseId]);
  const refresh = () =>
    api("/cases")
      .then(setCases)
      .catch((e) => setError(e.message));
  useEffect(() => {
    if (session?.user) refresh();
  }, [session?.user]);
  const authenticate = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    let fd = new FormData(e.currentTarget);
    setBusy(true);
    setError("");
    try {
      const data = await post(
        "/auth/" + (session?.setup_available ? "setup" : "login"),
        { username: fd.get("username"), password: fd.get("password") },
      );
      setSession({ ...session, user: data.user, setup_available: false });
      nav("home");
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };
  const logout = async () => {
    await post("/auth/logout");
    setSession({ ...session, user: null });
    setCases([]);
    setCaseId("");
    nav("home");
  };
  if (!session)
    return (
      <main className="loading">
        <Mark />
        <p>{error || "Connecting to the investigation workspace…"}</p>
      </main>
    );
  if (!session.user)
    return (
      <div className="auth-layout">
        <div className="auth-art">
          <div className="auth-brand">
            <Mark /> Mr. Sherlock
          </div>
          <div className="auth-copy">
            <span className="eyebrow">Digital investigations</span>
            <h1>
              Every finding
              <br />
              begins with
              <br />
              <em>evidence.</em>
            </h1>
            <p>
              Examine digital artifacts, reconstruct their relationships and
              keep findings traceable to their original sources.
            </p>
          </div>
          <div className="auth-lines">
            <div />
            <div />
            <div />
            <div />
          </div>
          <div className="auth-foot">
            Mr. Sherlock · A Multimodal Framework for Investigative Intelligence
          </div>
        </div>
        <main className="auth-main">
          <form className="auth-form" onSubmit={authenticate}>
            <span className="eyebrow">Investigator workspace</span>
            <h2>
              {session.setup_available ? "Create your account" : "Sign in"}
            </h2>
            <p>
              {session.setup_available
                ? "Set up the first investigator account on this local device."
                : "Access the investigation workspace and research archive."}
            </p>
            <label>
              Username
              <input
                name="username"
                required
                minLength={3}
                autoComplete="username"
              />
            </label>
            <label>
              Password
              <div className="password-field"><input
                name="password"
                type={visiblePassword ? "text" : "password"}
                required
                minLength={12}
                autoComplete={
                  session.setup_available ? "new-password" : "current-password"
                }
              /><button type="button" className="icon-btn" aria-label={visiblePassword ? "Hide password" : "Show password"} onClick={() => setVisiblePassword(v => !v)}>{visiblePassword ? <EyeOff size={18}/> : <Eye size={18}/>}</button></div>
            </label>
            {session.setup_available && (
              <small>Use at least 12 characters.</small>
            )}
            {error && (
              <div role="alert" className="alert danger">
                {error}
              </div>
            )}
            <Button type="submit" disabled={busy}>
              {busy
                ? "Please wait…"
                : session.setup_available
                  ? "Create investigator account"
                  : "Sign in"}
              <ArrowRight size={16} />
            </Button>
            {session.profile === "cloud" && (
              <div className="alert">
                Cloud demonstration: use only non-sensitive evidence. Local
                model inference and persistent custody storage require the local
                profile.
              </div>
            )}
          </form>
        </main>
      </div>
    );
  return (
    <div className="shell">
      <header className="topbar">
        <a className="brand" href="#home">
          <Mark />
          <span>
            Mr. Sherlock<small>Investigative intelligence</small>
          </span>
        </a>
        <nav className="topnav" aria-label="Main navigation">
          <button
            className={screen === "home" ? "active" : ""}
            onClick={() => nav("home")}
          >
            <LayoutDashboard size={16}/> Home
          </button>
          <button
            className={["cases", "case", "case-new"].includes(screen) ? "active" : ""}
            onClick={() => {
              refresh();
              nav("cases");
            }}
          >
            <FolderOpen size={16}/> Investigations
          </button>
          <button
            className={screen === "research" ? "active" : ""}
            onClick={() => nav("research")}
          >
            <BookOpen size={16}/> Research
          </button>
        </nav>
        <div className="account">
          <button className="command-trigger" title="Quick navigation (Ctrl+K)" onClick={() => setCommand(true)}><Search size={17}/><span>Quick find</span><kbd>Ctrl K</kbd></button>
          <span className="avatar">
            {session.user.username.slice(0, 1).toUpperCase()}
          </span>
          <span className="account-name">{session.user.username}</span>
          <button
            className="icon-btn"
            aria-label="Sign out"
            title="Sign out"
            onClick={logout}
          >
            <LogOut size={19} />
          </button>
        </div>
      </header>
      <dialog ref={commandRef} className="command-dialog" onClose={() => setCommand(false)} onCancel={() => setCommand(false)} aria-label="Quick navigation">
        <div className="command-search"><Search size={20}/><input aria-label="Find a workspace or case" placeholder="Find a workspace or case…" value={commandQuery} onChange={e=>setCommandQuery(e.target.value)} autoFocus/><button className="icon-btn" onClick={()=>setCommand(false)} aria-label="Close search"><X size={18}/></button></div>
        <div className="command-results">{[{title:"Home", target:"home"},{title:"Investigations",target:"cases"},{title:"New investigation",target:"case-new"},{title:"Research archive",target:"research"},...cases.map(c=>({title:c.title,target:"case",id:c.id}))].filter(x=>x.title.toLowerCase().includes(commandQuery.toLowerCase())).map((x:any)=><button key={x.id || x.target} onClick={()=>{if(x.id)setCaseId(x.id);nav(x.target);}}><FolderOpen size={16}/><span>{x.title}</span><ArrowRight size={15}/></button>)}</div>
      </dialog>
      {session.profile === "cloud" && (
        <div className="cloud-banner">
          <Shield size={15} /> Cloud demo · Data may be lost on restart. Local
          AI unavailable. Do not upload sensitive or real case evidence.
        </div>
      )}
      {error && (
        <div className="global-error" role="alert">
          {error}
          <button
            className="icon-btn"
            onClick={() => setError("")}
            aria-label="Dismiss"
          >
            <X size={15} />
          </button>
        </div>
      )}
      {screen === "home" ? (
        <main className="home">
          <div className="home-heading">
            <div>
              <span className="eyebrow">Investigation workspace</span>
              <h1>Follow the evidence.</h1>
              <p>
                Manage the full investigation lifecycle or review the
                accompanying research.
              </p>
            </div>
            <div className="date-block">
              {new Date().toLocaleDateString(undefined, {
                weekday: "long",
                month: "long",
                day: "numeric",
                year: "numeric",
              })}
            </div>
          </div>
          <div className="workspace-stats" aria-label="Investigation summary">
            <div><FolderOpen size={18}/><span>Registered cases<strong>{cases.length}</strong></span></div>
            <div><Workflow size={18}/><span>In progress<strong>{cases.filter(c=>c.status!=="submitted").length}</strong></span></div>
            <div><Database size={18}/><span>Preserved artifacts<strong>{cases.reduce((n,c)=>n+(c.evidence_count||0),0)}</strong></span></div>
            <div><Check size={18}/><span>Submitted cases<strong>{cases.filter(c=>c.status==="submitted").length}</strong></span></div>
          </div>
          <div className="portal-grid">
            <article className="portal-card investigation-card">
              <div className="portal-head">
                <span>Portal A</span>
                <span className="portal-icon">
                  <Fingerprint size={32} />
                </span>
              </div>
              <h2>Investigations</h2>
              <p>
                Collect, examine and correlate multimodal evidence using a
                structured, 14-stage investigative workflow.
              </p>
              <div className="portal-facts">
                <span>
                  <FolderOpen size={17} />
                  {cases.length} registered{" "}
                  {cases.length === 1 ? "case" : "cases"}
                </span>
                <span>
                  <Workflow size={17} />
                  14 investigation stages
                </span>
              </div>
              <Button
                onClick={() => {
                  refresh();
                  nav("cases");
                }}
              >
                Open investigation workspace <ArrowUpRight size={17} />
              </Button>
            </article>
            <article className="portal-card research-card">
              <div className="portal-head">
                <span>Portal B</span>
                <span className="portal-icon">
                  <BookOpen size={30} />
                </span>
              </div>
              <h2>Research</h2>
              <p>
                Explore the journal manuscript, experimental evidence,
                literature reviews and reproducibility records.
              </p>
              <div className="portal-facts">
                <span>
                  <FileText size={17} />
                  Journal manuscript
                </span>
                <span>
                  <Archive size={17} />
                  Research archive
                </span>
              </div>
              <Button kind="outline" onClick={() => nav("research")}>
                Open research workspace <ArrowUpRight size={17} />
              </Button>
            </article>
          </div>
          <section className="home-bottom">
            <div className="section-head">
              <h2>Recent investigations</h2>
              <button className="text-button" onClick={() => nav("cases")}>
                View all <ChevronRight size={16} />
              </button>
            </div>
            {cases.length ? (
              <div className="recent-list">
                {cases.slice(0, 4).map((c) => (
                  <button
                    key={c.id}
                    onClick={() => {
                      setCaseId(c.id);
                      nav("case");
                    }}
                  >
                    <span className="file-icon">
                      <FolderOpen size={21} />
                    </span>
                    <span>
                      <strong>{c.title}</strong>
                      <small>
                        {time(c.created)} · {c.evidence_count} evidence files
                      </small>
                    </span>
                    <Pill value={c.status} />
                    <ChevronRight size={18} />
                  </button>
                ))}
              </div>
            ) : (
              <div className="empty home-empty"><FolderOpen size={32}/><strong>No investigations registered</strong><p>Register a case to begin collecting and examining evidence.</p><Button onClick={()=>nav("case-new")}><Plus size={16}/> New investigation</Button></div>
            )}
          </section>
        </main>
      ) : screen === "research" ? (
        <Research />
      ) : screen === "case" && caseId ? (
        <Investigation
          id={caseId}
          onBack={() => {
            refresh();
            nav("cases");
          }}
        />
      ) : (
        <CaseList
          key={screen}
          initiallyOpen={screen === "case-new"}
          cases={cases}
          onOpen={(id) => {
            setCaseId(id);
            nav("case");
          }}
          refresh={refresh}
        />
      )}
    </div>
  );
}

function Research() {
  const [availability, setAvailability] = useState<boolean | null>(null),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  useEffect(() => {
    api("/health")
      .then((x) => setAvailability(x.research_available))
      .catch(() => setAvailability(false));
  }, []);
  const upload = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await post("/research/import", new FormData(e.currentTarget));
      setAvailability(true);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <main className="research-host">
      {availability === null ? (
        <Empty>Opening the research archive…</Empty>
      ) : availability ? (
        <iframe
          title="Portal B research dashboard"
          src="/research/index.html"
        />
      ) : (
        <section className="unavailable">
          <BookOpen size={32} />
          <h1>Research archive</h1>
          <p>
            This deployment does not contain the unpublished archive. Use the
            complete local research package or configure the private research
            directory.
          </p>
          <p className="muted">
            No research outcomes have been generated or substituted for missing
            files.
          </p>
          <form className="editor" onSubmit={upload}>
            <label>
              Import the private Portal B ZIP archive
              <input type="file" name="file" accept=".zip" required />
            </label>
            <small>
              Only upload research you are authorized to store. Cloud archive
              storage is temporary.
            </small>
            <Button type="submit" disabled={busy}>
              {busy ? "Validating archive…" : "Import research archive"}
            </Button>
            {error && <div className="alert danger">{error}</div>}
          </form>
        </section>
      )}
    </main>
  );
}

function CaseList({
  cases,
  onOpen,
  refresh,
  initiallyOpen = false,
}: {
  initiallyOpen?: boolean;
  cases: any[];
  onOpen: (id: string) => void;
  refresh: () => void;
}) {
  const [show, setShow] = useState(initiallyOpen),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [q, setQ] = useState(""),
    [statusFilter, setStatusFilter] = useState(""),
    [sort, setSort] = useState("newest");
  const filtered = cases.filter(c=>(c.title+" "+c.description).toLowerCase().includes(q.toLowerCase()) && (!statusFilter || c.status===statusFilter)).sort((a,b)=>sort==="title"?a.title.localeCompare(b.title):sort==="oldest"?Date.parse(a.created)-Date.parse(b.created):Date.parse(b.created)-Date.parse(a.created));
  useEffect(()=>{if(!show)return;const listener=(e:KeyboardEvent)=>{if(e.key==="Escape")setShow(false)};window.addEventListener("keydown",listener);return()=>window.removeEventListener("keydown",listener)},[show]);
  const create = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    const fd = new FormData(e.currentTarget);
    try {
      const r = await post("/cases", {
        title: fd.get("title"),
        description: fd.get("description"),
        investigator: fd.get("investigator"),
      });
      refresh();
      onOpen(r.id);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <main className="page">
      <div className="page-heading">
        <div>
          <span className="eyebrow">Portal A</span>
          <h1>Investigations</h1>
          <p>
            Register cases, preserve evidence and approve the final findings.
          </p>
        </div>
        <Button onClick={() => setShow(true)}>
          <Plus size={17} /> New investigation
        </Button>
      </div>
      <div className="filter-row">
        <label className="search">
          <Search size={17} />
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search cases"
          />
        </label>
        <div className="list-controls"><select aria-label="Filter by case status" value={statusFilter} onChange={e=>setStatusFilter(e.target.value)}><option value="">All statuses</option>{[...new Set(cases.map(c=>c.status))].map(s=><option key={s} value={s}>{human(s)}</option>)}</select><select aria-label="Sort cases" value={sort} onChange={e=>setSort(e.target.value)}><option value="newest">Newest first</option><option value="oldest">Oldest first</option><option value="title">Title A–Z</option></select><span aria-live="polite">{filtered.length} of {cases.length} cases</span></div>
      </div>
      <div className="case-grid">
        {filtered.map((c) => (
            <button
              className="case-card"
              key={c.id}
              onClick={() => onOpen(c.id)}
            >
              <div className="case-card-top">
                <span className="file-icon">
                  <FolderOpen size={22} />
                </span>
                <Pill value={c.status} />
              </div>
              <h3>{c.title}</h3>
              <p>{c.description || "No incident description recorded."}</p>
              <div className="progressline">
                <span style={{ width: `${(c.completed_count / 14) * 100}%` }} />
              </div>
              <div className="card-foot">
                <span>
                  {c.completed_count}/14 stages · {c.evidence_count} files
                </span>
                <ArrowUpRight size={17} />
              </div>
            </button>
          ))}
      </div>
      {!!cases.length && !filtered.length && <div className="empty"><p>No matching cases.</p><Button kind="outline" onClick={()=>{setQ("");setStatusFilter("")}}>Clear filters</Button></div>}
      {!cases.length && (
        <Empty>
          There are no registered investigations. Use “New investigation” to
          start.
        </Empty>
      )}
      {show && (
        <div className="modal-backdrop" onClick={() => setShow(false)}>
          <form
            className="modal"
            onClick={(e) => e.stopPropagation()}
            onSubmit={create}
          >
            <div className="section-head">
              <h2>Register an investigation</h2>
              <button
                type="button"
                className="icon-btn"
                aria-label="Close"
                onClick={() => setShow(false)}
              >
                <X size={20} />
              </button>
            </div>
            <label>
              Case title
              <input name="title" required maxLength={160} />
            </label>
            <label>
              Investigator
              <input name="investigator" required />
            </label>
            <label>
              Initial incident description
              <textarea name="description" rows={5} />
            </label>
            {error && <div className="alert danger">{error}</div>}
            <Button disabled={busy} type="submit">
              {busy ? "Registering…" : "Create case"}
              <ArrowRight size={16} />
            </Button>
          </form>
        </div>
      )}
    </main>
  );
}

function Graph({ data }: { data: any }) {
  const ref = useRef<HTMLDivElement>(null);
  const graph = useRef<cytoscape.Core | null>(null);
  const [node,setNode] = useState<any>(null);
  useEffect(() => {
    if (!ref.current || !data?.nodes?.length) return;
    const cy = cytoscape({
      container: ref.current,
      elements: [
        ...data.nodes.map((n: any) => ({ data: n })),
        ...data.edges.map((e: any) => ({ data: e })),
      ],
      style: [
        {
          selector: "node",
          style: {
            "background-color": "#456d62",
            label: "data(label)",
            color: "#26352e",
            "font-size": "9px",
            "text-valign": "bottom",
            "text-wrap": "ellipsis",
            "text-max-width": "95px",
            width: 15,
            height: 15,
          },
        },
        {
          selector: 'node[kind = "evidence"]',
          style: { "background-color": "#b68550", width: 27, height: 27 },
        },
        {
          selector: "edge",
          style: {
            width: 1,
            "line-color": "#afbbb5",
            "curve-style": "bezier",
            "target-arrow-shape": "triangle",
            "target-arrow-color": "#afbbb5",
          },
        },
        {
          selector: 'edge[status = "contradicted"]',
          style: { "line-color": "#bd5844", "line-style": "dashed" },
        },
        {
          selector: 'edge[status = "candidate"]',
          style: { "line-style": "dashed" },
        },
      ],
      layout: {
        name: "cose",
        animate: false,
        padding: 35,
        idealEdgeLength: 80,
      },
      minZoom: 0.2,
      maxZoom: 3,
    });
    graph.current=cy;
    cy.on("tap", "node", event=>{setNode(event.target.data());});
    return () => {cy.destroy();graph.current=null;};
  }, [JSON.stringify(data)]);
  return data?.nodes?.length ? (
    <section className="graph-panel"><div className="graph-toolbar"><div className="graph-key"><span className="key-dot evidence-dot"/> Evidence <span className="key-dot"/> Observation</div><div className="graph-actions"><button className="icon-btn" aria-label="Zoom out" onClick={()=>{const c=graph.current;if(c)c.zoom(c.zoom()/1.25)}}><Minus size={17}/></button><button className="icon-btn" aria-label="Zoom in" onClick={()=>{const c=graph.current;if(c)c.zoom(c.zoom()*1.25)}}><Plus size={17}/></button><button className="icon-btn" aria-label="Fit graph" onClick={()=>graph.current?.fit(undefined,35)}><Maximize size={17}/></button></div></div><div className="graph-box" ref={ref}/>{node && <div className="graph-inspector"><strong>{node.label || node.id}</strong><span>{human(node.kind || "node")}</span><button className="icon-btn" onClick={()=>setNode(null)} aria-label="Dismiss node details"><X size={16}/></button></div>}</section>
  ) : (
    <Empty>No graph nodes yet. Examine evidence first.</Empty>
  );
}

function Investigation({ id, onBack }: { id: string; onBack: () => void }) {
  const [d, setD] = useState<any>(null),
    [step, setStep] = useState(1),
    [tab, setTab] = useState("stage"),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [selected, setSelected] = useState<string[]>([]),
    [ans, setAns] = useState<any>(null),
    [query, setQuery] = useState(""),
    [filter, setFilter] = useState("");
  const first = useRef(true);
  const base = `/cases/${id}`;
  const load = () =>
    api(base)
      .then((x) => {
        setD(x);
        if (first.current) {
          setStep(Math.min(14, (x.completed?.length || 0) + 1));
          first.current = false;
        }
      })
      .catch((e) => setError(e.message));
  useEffect(() => {
    first.current = true;
    load();
    const i = setInterval(load, 2500);
    return () => clearInterval(i);
  }, [id]);
  const perform = async (fn: () => Promise<any>) => {
    setBusy(true);
    setError("");
    try {
      await fn();
      await load();
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };
  const go = (i: number) => {
    setStep(i);
    setTab("stage");
    setSelected([]);
    setError("");
  };
  const record = async (e: React.FormEvent<HTMLFormElement>, kind: string) => {
    e.preventDefault();
    const form = e.currentTarget;
    const fd = new FormData(form);
    await perform(async () => {
      await post(base + "/entries", {
        kind,
        text: fd.get("text"),
        status: fd.get("status") || "draft",
        refs: kind === "finding" ? selected : [],
      });
      form.reset();
      setSelected([]);
    });
  };
  const upload = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const f = e.currentTarget;
    const fd = new FormData(f);
    const files = fd
      .getAll("file")
      .filter((x) => x instanceof File && x.size > 0);
    await perform(async () => {
      for (const file of files) {
        const body = new FormData();
        body.append("file", file);
        body.append("source", String(fd.get("source") || ""));
        await post(base + "/evidence", body);
      }
      f.reset();
    });
  };
  if (!d)
    return (
      <main className="page">
        <Button kind="text" onClick={onBack}>
          <ArrowLeft size={16} /> Investigations
        </Button>
        <Empty>{error || "Loading case…"}</Empty>
      </main>
    );
  const activeJobs = d.jobs.filter((j: any) =>
    ["queued", "running"].includes(j.status),
  );
  const completed = d.completed.length;
  const entryList = (kind: string) => (
    <div className="records">
      {d.entries.filter((x: any) => x.kind === kind).length ? (
        d.entries
          .filter((x: any) => x.kind === kind)
          .map((x: any) => (
            <article className="record" key={x.id}>
              <div className="section-head">
                <Pill value={x.status} />
                <small>{time(x.created)}</small>
              </div>
              <p>{x.text}</p>
              {x.refs.length > 0 && (
                <small>
                  {x.refs.length} supporting observation reference(s)
                </small>
              )}
            </article>
          ))
      ) : (
        <Empty>No {human(kind)} records yet.</Empty>
      )}
    </div>
  );
  const entryForm = (kind: string) => (
    <form className="editor" key={kind} onSubmit={(e) => record(e, kind)}>
      <label>
        {entryLabel[kind] || human(kind)}
        <textarea
          name="text"
          required
          rows={4}
          placeholder="Record the relevant details…"
        />
      </label>
      {kind === "finding" && (
        <>
          <label>
            Review status
            <select name="status">
              <option value="draft">Draft / unverified</option>
              <option value="verified">Verified by investigator</option>
              <option value="rejected">Rejected</option>
            </select>
          </label>
          <div className="reference-list">
            <strong>Select supporting observations</strong>
            {d.observations
              .filter((o: any) => o.kind === "extracted")
              .slice(0, 100)
              .map((o: any) => (
                <label key={o.id} className="check-row">
                  <input
                    type="checkbox"
                    checked={selected.includes(o.id)}
                    onChange={(e) =>
                      setSelected(
                        e.target.checked
                          ? [...selected, o.id]
                          : selected.filter((x) => x !== o.id),
                      )
                    }
                  />
                  <span>
                    {o.filename} · {o.locator}
                    <small>{o.text.slice(0, 150)}</small>
                  </span>
                </label>
              ))}
          </div>
        </>
      )}
      <Button type="submit" disabled={busy}>
        <Plus size={16} /> Save record
      </Button>
    </form>
  );
  const evidenceList = () => (
    <div className="records">
      {d.evidence.length ? (
        d.evidence.map((e: any) => (
          <article key={e.id} className="record">
            <div className="section-head">
              <span className="row-title">
                <FileText size={18} />
                {e.filename}
              </span>
              <Pill value={e.status} />
            </div>
            <small>
              {human(e.modality)} · {size(e.size)} · {time(e.created)}
            </small>
            <div className="hash" title={e.sha256}>
              SHA-256: {e.sha256}
            </div>
            {e.source && <p>{e.source}</p>}
            {e.details?.warnings?.map((w: string, i: number) => (
              <div className="warning-text" key={i}>
                {w}
              </div>
            ))}
            <div className="actions">
              <a
                className="btn outline"
                href={`/api${base}/evidence/${e.id}/download`}
              >
                <Download size={15} /> Original
              </a>
              <Button
                kind="outline"
                disabled={busy || ["processing", "queued"].includes(e.status)}
                onClick={() =>
                  perform(() => post(base + `/evidence/${e.id}/retry`))
                }
              >
                <RefreshCw size={14} /> Re-examine
              </Button>
            </div>
          </article>
        ))
      ) : (
        <Empty>No evidence preserved yet.</Empty>
      )}
    </div>
  );
  const observations = () => (
    <>
      <label className="search">
        <Search size={17} />
        <input
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          placeholder="Filter observations"
        />
      </label>
      <div className="records">
        {d.observations
          .filter((o: any) =>
            (o.filename + " " + o.text + " " + o.locator)
              .toLowerCase()
              .includes(filter.toLowerCase()),
          )
          .slice(0, 150)
          .map((o: any) => (
            <article className="record" key={o.id}>
              <div className="section-head">
                <span className="row-title">{o.filename}</span>
                <Pill value={o.kind} />
              </div>
              <small>
                {o.locator} · {o.method}
              </small>
              <p className="excerpt">{o.text}</p>
              <small className="mono">Observation: {o.id}</small>
            </article>
          ))}
        {!d.observations.length && (
          <Empty>Examination has not produced observations yet.</Empty>
        )}
      </div>
    </>
  );
  const relations = (onlyConflict = false) => (
    <div className="records">
      {d.relations
        .filter(
          (r: any) =>
            !onlyConflict ||
            r.kind === "temporal_discrepancy" ||
            r.status === "contradicted",
        )
        .map((r: any) => (
          <article className="record" key={r.id}>
            <div className="section-head">
              <h4>{human(r.kind)}</h4>
              <Pill value={r.status} />
            </div>
            <p>{r.reason}</p>
            <div className="relation-sources">
              {[r.left_id, r.right_id].map((i: string) => {
                const o = d.observations.find((x: any) => x.id === i);
                return (
                  <div key={i}>
                    <strong>{o?.filename || i}</strong>
                    <small>{o?.locator}</small>
                    <p>{o?.text.slice(0, 200)}</p>
                  </div>
                );
              })}
            </div>
            <form
              className="inline-form"
              onSubmit={(e) => {
                e.preventDefault();
                const fd = new FormData(e.currentTarget);
                perform(() =>
                  post(base + `/relations/${r.id}/review`, {
                    status: fd.get("status"),
                    reason: fd.get("reason"),
                  }),
                );
              }}
            >
              <select
                name="status"
                aria-label="Relationship review"
                defaultValue={r.status}
              >
                <option value="candidate">Candidate</option>
                <option value="supported">Supported</option>
                <option value="contradicted">Contradicted</option>
                <option value="insufficient">Insufficient evidence</option>
              </select>
              <input name="reason" required placeholder="Review reason" />
              <Button kind="outline" type="submit" disabled={busy}>
                Review
              </Button>
            </form>
          </article>
        ))}
      {!d.relations.filter(
        (r: any) =>
          !onlyConflict ||
          r.kind === "temporal_discrepancy" ||
          r.status === "contradicted",
      ).length && (
        <Empty>
          No matching relationship candidates. Absence of a candidate is not
          proof that no relationship exists.
        </Empty>
      )}
    </div>
  );
  const reportActions = () => (
    <div className="actions">
      <a className="btn solid" href={`/api${base}/report`}>
        <Download size={16} /> Export PDF report
      </a>
      <a className="btn outline" href={`/api${base}/export`}>
        <Download size={16} /> Export case record
      </a>
    </div>
  );
  const stageContent = () => {
    const kind = entryFor[step];
    if (step === 1)
      return (
        <div className="detail-panel">
          <h3>Case registration</h3>
          <dl>
            <dt>Case ID</dt>
            <dd className="mono">{d.id}</dd>
            <dt>Investigator</dt>
            <dd>{d.investigator}</dd>
            <dt>Date received</dt>
            <dd>{time(d.created)}</dd>
            <dt>Initial description</dt>
            <dd>{d.description || "Not supplied"}</dd>
          </dl>
        </div>
      );
    if (step === 6)
      return (
        <>
          <form onSubmit={upload} className="editor">
            <div className="upload-area">
              <Upload size={30} />
              <strong>Preserve original evidence</strong>
              <input type="file" name="file" required multiple />
              <small>
                Images, videos, audio, text, PDF, DOCX, XLSX · configured
                file-size limit applies
              </small>
            </div>
            <label>
              Source and collection notes
              <textarea
                name="source"
                rows={2}
                placeholder="Where did the evidence come from?"
              />
            </label>
            <Button type="submit" disabled={busy}>
              <Upload size={16} /> Preserve and examine
            </Button>
          </form>
          {evidenceList()}
        </>
      );
    if (step === 7)
      return (
        <>
          {evidenceList()}
          <h3 className="subhead">Examination observations</h3>
          {observations()}
        </>
      );
    if (step === 8)
      return (
        <>
          <div className="actions">
            <Button
              onClick={() => perform(() => post(base + "/correlate"))}
              disabled={busy}
            >
              <GitBranch size={16} /> Analyze relationships
            </Button>
          </div>
          <Graph data={d.graph} />
          {relations()}
        </>
      );
    if (step === 9)
      return (
        <>
          <div className="alert">
            Different date strings are discrepancy candidates only.
            Investigators must determine whether they describe the same event.
          </div>
          {relations(true)}
        </>
      );
    if (step === 11)
      return (
        <div className="timeline">
          {d.timeline.length ? (
            d.timeline.map((t: any, i: number) => (
              <article key={i}>
                <time>{t.timestamp}</time>
                <p>{t.text}</p>
                <small>
                  {t.locator} · {t.status}
                </small>
              </article>
            ))
          ) : (
            <Empty>
              No parseable recorded timestamp found in extracted observations.
            </Empty>
          )}
        </div>
      );
    return kind ? (
      <>
        {[13, 14].includes(step) && reportActions()}
        {entryForm(kind)}
        {entryList(kind)}
      </>
    ) : null;
  };
  return (
    <main className="investigation">
      <aside className="case-sidebar">
        <button className="text-button back" onClick={onBack}>
          <ArrowLeft size={16} /> All investigations
        </button>
        <div className="side-title">Investigation lifecycle</div>
        <div className="side-progress">
          <div>
            <strong>{completed} of 14</strong>
            <span>{Math.round((completed / 14) * 100)}%</span>
          </div>
          <div className="progressline">
            <span style={{ width: `${(completed / 14) * 100}%` }} />
          </div>
        </div>
        <nav aria-label="Investigation lifecycle">
          {steps.map((name, i) => (
            <button
              key={name}
              className={`${tab === "stage" && step === i + 1 ? "selected" : ""}`}
              onClick={() => go(i + 1)}
            >
              <span
                className={`step-num ${d.completed.includes(i + 1) ? "done" : ""}`}
              >
                {d.completed.includes(i + 1) ? <Check size={14} /> : i + 1}
              </span>
              <span>{name}</span>
            </button>
          ))}
        </nav>
      </aside>
      <div className="case-main">
        <header className="case-header">
          <div>
            <span className="eyebrow">Case workspace</span>
            <h1>{d.title}</h1>
            <p>
              {d.investigator} · {time(d.created)}
            </p>
          </div>
          <Pill value={d.status} />
        </header>
        <div className="case-tabs">
          {[
            ["stage", "Current stage"],
            ["evidence", "Evidence"],
            ["observations", "Observations"],
            ["graph", "Relationships"],
            ["assistant", "Ask evidence"],
            ["analysis", "Analysis"],
            ["audit", "Custody log"],
            ["whatif", "What-if"],
          ].map(([id, label]) => (
            <button
              className={tab === id ? "active" : ""}
              key={id}
              onClick={() => {
                setTab(id);
                setError("");
              }}
            >
              {label}
            </button>
          ))}
        </div>
        {activeJobs.length > 0 && (
          <div className="activity">
            <span className="spinner" />
            {activeJobs.length} examination task(s) in progress
          </div>
        )}
        {error && (
          <div className="alert danger" role="alert">
            {error}
          </div>
        )}
        <div className="case-content">
          {tab === "stage" ? (
            <>
              <div className="stage-heading">
                <span className="eyebrow">Stage {step} / 14</span>
                <h2>{steps[step - 1]}</h2>
                <p>{descriptions[step - 1]}</p>
              </div>
              {stageContent()}
              <div className="stage-footer">
                <Button
                  kind="outline"
                  disabled={step === 1}
                  onClick={() => go(step - 1)}
                >
                  <ArrowLeft size={16} /> Previous
                </Button>
                <Button
                  disabled={busy}
                  onClick={() =>
                    perform(async () => {
                      await post(base + `/steps/${step}`);
                      if (step < 14) go(step + 1);
                    })
                  }
                >
                  {d.completed.includes(step)
                    ? "Continue"
                    : step === 14
                      ? "Submit reviewed case"
                      : "Mark stage complete"}
                  <ArrowRight size={16} />
                </Button>
              </div>
            </>
          ) : tab === "evidence" ? (
            <>
              <h2>Evidence inventory</h2>
              {evidenceList()}
            </>
          ) : tab === "observations" ? (
            <>
              <h2>Observations</h2>
              {observations()}
            </>
          ) : tab === "graph" ? (
            <>
              <h2>Evidence relationships</h2>
              <Graph data={d.graph} />
              {relations()}
            </>
          ) : tab === "assistant" ? (
            <>
              <h2>Ask the evidence</h2>
              <p className="muted">
                Retrieve source excerpts and inspect their original context. A
                match is not a verified conclusion.
              </p>
              <form
                className="editor"
                onSubmit={(e) => {
                  e.preventDefault();
                  const options = new FormData(e.currentTarget);
                  const assisted = options.get("assisted") === "on",
                    semantic = options.get("semantic") === "on";
                  perform(async () =>
                    setAns(
                      await post(base + "/ask", {
                        question: query,
                        model_assisted: assisted,
                        semantic,
                      }),
                    ),
                  );
                }}
              >
                <label>
                  Investigation question
                  <textarea
                    required
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    rows={3}
                  />
                </label>
                <label className="check-row">
                  <input type="checkbox" name="assisted" /> Use local model to
                  select exact source quotations (slower)
                </label>
                <label className="check-row">
                  <input type="checkbox" name="semantic" /> Include optional
                  semantic retrieval candidates
                </label>
                <Button disabled={busy} type="submit">
                  <Search size={16} /> Retrieve evidence
                </Button>
              </form>
              {ans && (
                <div className="answer">
                  <Pill value={ans.status} />
                  <p>{ans.answer}</p>
                  {ans.sources.map((r: any) => (
                    <article className="record" key={r.observation_id}>
                      <strong>
                        {d.evidence.find((e: any) => e.id === r.evidence_id)
                          ?.filename || r.evidence_id}
                      </strong>
                      <small>
                        {r.locator} · {r.method}
                      </small>
                      <p className="excerpt">{r.excerpt}</p>
                      <a
                        className="text-button"
                        href={`/api${base}/evidence/${r.evidence_id}/download`}
                      >
                        Download original <ArrowUpRight size={14} />
                      </a>
                    </article>
                  ))}
                  {ans.semantic_note && (
                    <p className="muted">{ans.semantic_note}</p>
                  )}
                  {ans.semantic_candidates?.length > 0 && (
                    <>
                      <h3>
                        Semantic retrieval candidates (not verified support)
                      </h3>
                      {ans.semantic_candidates.map((r: any) => (
                        <article className="record" key={r.observation_id}>
                          <Pill value="candidate" />
                          <p>{r.excerpt}</p>
                          <small>
                            {r.locator} · cosine similarity{" "}
                            {r.similarity.toFixed(3)}
                          </small>
                        </article>
                      ))}
                    </>
                  )}
                </div>
              )}
            </>
          ) : tab === "analysis" ? (
            <AnalysisTools data={d} base={base} />
          ) : tab === "audit" ? (
            <>
              <h2>Chain of custody</h2>
              <div className="alert">
                Audit hash chain:{" "}
                {d.audit_valid ? "consistent" : "integrity mismatch"}. A
                consistent chain is not independently notarized proof.
              </div>
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Time</th>
                      <th>Actor</th>
                      <th>Action</th>
                      <th>Detail</th>
                    </tr>
                  </thead>
                  <tbody>
                    {d.audit.map((x: any) => (
                      <tr key={x.id}>
                        <td>{time(x.created)}</td>
                        <td>{x.actor}</td>
                        <td>{x.action}</td>
                        <td>{x.detail}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {reportActions()}
            </>
          ) : (
            <>
              <h2>What-if investigation</h2>
              <div className="alert">
                Hypothetical scenarios are isolated from actual findings and
                cannot modify verified evidence.
              </div>
              {entryForm("what_if")}
              {entryList("what_if")}
            </>
          )}
        </div>
      </div>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
