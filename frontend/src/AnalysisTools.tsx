import React, { useState } from "react";
import { GitBranch, Search, AlertTriangle } from "lucide-react";
export function AnalysisTools({ data, base }: { data: any; base: string }) {
  const [result, setResult] = useState<any>(null),
    [patterns, setPatterns] = useState<any>(null),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  async function request(path: string, body?: any) {
    setBusy(true);
    setError("");
    try {
      const r = await fetch("/api" + base + path, {
        credentials: "same-origin",
        ...(body
          ? {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify(body),
            }
          : {}),
      });
      const d = await r.json();
      if (!r.ok) throw Error(d.detail || "Request failed");
      return d;
    } catch (e: any) {
      setError(e.message);
      return null;
    } finally {
      setBusy(false);
    }
  }
  const entries = data.evidence;
  return (
    <>
      <h2>Evidence analysis</h2>
      <p className="muted">
        Compare extracted identifiers and review cross-case leads. Similarity is
        not proof.
      </p>
      {error && <div className="alert danger">{error}</div>}
      <form
        className="editor"
        onSubmit={async (e) => {
          e.preventDefault();
          const f = new FormData(e.currentTarget);
          setResult(
            await request("/compare", {
              left: f.get("left"),
              right: f.get("right"),
            }),
          );
        }}
      >
        <h3>Compare evidence</h3>
        <label>
          First original
          <select name="left" required>
            {entries.map((x: any) => (
              <option key={x.id} value={x.id}>
                {x.filename}
              </option>
            ))}
          </select>
        </label>
        <label>
          Second original
          <select name="right" required defaultValue={entries[1]?.id}>
            {entries.map((x: any) => (
              <option key={x.id} value={x.id}>
                {x.filename}
              </option>
            ))}
          </select>
        </label>
        <button
          className="btn solid"
          type="submit"
          disabled={busy || entries.length < 2}
        >
          <GitBranch size={16} /> Compare sources
        </button>
      </form>
      {result && (
        <section className="record">
          <h3>Comparison result</h3>
          {Object.entries(result)
            .filter(([k]) => k !== "limitations")
            .map(([k, v]: any) => (
              <p key={k}>
                <strong>{k.replaceAll("_", " ")}:</strong>{" "}
                {v.length ? v.join(", ") : "No extracted matches"}
              </p>
            ))}
          <small>{result.limitations}</small>
        </section>
      )}
      <section className="editor">
        <h3>Cross-case patterns</h3>
        <p className="muted">
          Search only cases owned by your account for exact recurring
          identifiers.
        </p>
        <button
          className="btn outline"
          disabled={busy}
          onClick={async () => setPatterns(await request("/patterns"))}
        >
          <Search size={16} /> Search authorized cases
        </button>
        {patterns && (
          <>
            <small>{patterns.limitations}</small>
            {patterns.matches.length ? (
              patterns.matches.map((p: any, i: number) => (
                <div className="record" key={i}>
                  <strong>{p.case_title}</strong>
                  <p>{p.identifiers.join(", ")}</p>
                  <small>
                    {p.locator} · {p.status}
                  </small>
                </div>
              ))
            ) : (
              <div className="empty">No exact shared identifiers found.</div>
            )}
          </>
        )}
      </section>
      <section className="editor">
        <h3>
          <AlertTriangle size={16} /> Recorded anomaly candidates
        </h3>
        {data.anomalies?.length ? (
          data.anomalies.map((a: any, i: number) => (
            <div className="record" key={i}>
              <p>{a.reason}</p>
              <small>{a.observation_id} · candidate only</small>
            </div>
          ))
        ) : (
          <p className="muted">
            No invalid calendar strings flagged by this check. Other kinds of
            anomalies may still exist.
          </p>
        )}
      </section>
    </>
  );
}
