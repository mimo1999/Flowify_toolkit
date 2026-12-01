import React, { useEffect, useState } from "react";
import { useFlowStore } from "../store.js";
import { CloseIcon } from "./Inspector.jsx";
import { ago } from "./QueuePanel.jsx";

// Compare commits: pick an older "from" and a newer "to" on the branch shown in the sidebar, and the
// change between them is reviewed like a pull request (the "to" commit is checked out on its own).
export default function ComparePanel() {
  const commits = useFlowStore((s) => s.commits);
  const error = useFlowStore((s) => s.commitsError);
  const branch = useFlowStore((s) => s.branch);
  const opening = useFlowStore((s) => s.openingRef);
  const openBranch = useFlowStore((s) => s.openBranch);
  const close = useFlowStore((s) => s.closeReview);
  const [from, setFrom] = useState(1);
  const [to, setTo] = useState(0);
  useEffect(() => { setFrom(1); setTo(0); }, [commits]);

  const list = commits || [];
  const a = list[from], b = list[to];
  const ok = a && b && from > to;
  const compare = () => ok && openBranch(b.short, a.short, b.short);

  return (
    <section aria-label="Compare commits" className="absolute inset-0 z-30 flex flex-col bg-[#0a0f1a]">
      <div className="flex items-center gap-3 px-4 py-3 border-b border-[#1a2540] shrink-0">
        <h2 className="text-base font-semibold text-white">Compare commits</h2>
        {branch && <span className="text-xs text-slate-400 truncate">on <span translate="no" className="font-mono text-slate-300">{branch}</span></span>}
        <button type="button" onClick={close} aria-label="Close, back to the code"
          className="ml-auto w-8 h-8 shrink-0 rounded-lg flex items-center justify-center text-slate-400 hover:text-white hover:bg-slate-800"><CloseIcon /></button>
      </div>

      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3 border-b border-[#1a2540] shrink-0">
        <p className="text-sm text-slate-300 min-w-0">
          {ok ? <>From <span translate="no" className="font-mono text-white">{a.short}</span> to <span translate="no" className="font-mono text-white">{b.short}</span>: {from - to} commit{from - to === 1 ? "" : "s"}</>
              : list.length < 2 ? "This branch needs at least two commits." : "Pick a “from” commit older than the “to” commit."}
        </p>
        <button type="button" onClick={compare} disabled={!ok || !!opening}
          className="ml-auto px-3 py-1.5 rounded-lg text-sm font-medium bg-blue-600 hover:bg-blue-500 text-white disabled:opacity-40">
          {opening ? "Opening…" : "Review the change"}
        </button>
      </div>
      {error && <div role="alert" className="m-4 text-sm text-rose-300 bg-rose-950/40 border border-rose-900/60 rounded-lg p-2.5 break-words">{error}</div>}
      {opening && <p role="status" className="px-4 py-3 text-sm text-slate-300">Checking out <span translate="no" className="font-mono">{b?.short}</span> and reading it. The first time takes a while on a large repository.</p>}

      <div className="flex-1 min-h-0 overflow-y-auto scroll-contain">
        {!commits && !error && <p role="status" className="px-4 py-6 text-sm text-slate-400">Listing commits…</p>}
        {list.length > 0 && (
          <table className="w-full max-w-4xl text-sm">
            <thead>
              <tr className="text-xs text-slate-400 text-left">
                <th scope="col" className="pl-4 py-2 w-14 font-semibold">From</th>
                <th scope="col" className="py-2 w-14 font-semibold">To</th>
                <th scope="col" className="py-2 pr-4 font-semibold">Commit</th>
              </tr>
            </thead>
            <tbody>
              {list.map((c, i) => {
                const inside = ok && i < from && i >= to;
                return (
                  <tr key={c.sha} className={`border-t border-[#131c31] ${inside ? "bg-blue-950/30" : ""}`}>
                    <td className="pl-4 py-2"><input type="radio" name="from" checked={from === i} onChange={() => setFrom(i)} aria-label={`From ${c.short}`} className="accent-blue-500" /></td>
                    <td className="py-2"><input type="radio" name="to" checked={to === i} onChange={() => setTo(i)} aria-label={`To ${c.short}`} className="accent-blue-500" /></td>
                    <td className="py-2 pr-4 min-w-0">
                      <span className="block text-slate-100 truncate max-w-[60ch]">{c.subject}</span>
                      <span className="block text-xs text-slate-400"><span translate="no" className="font-mono">{c.short}</span> · {c.author} · {ago(c.when)}</span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
    </section>
  );
}
