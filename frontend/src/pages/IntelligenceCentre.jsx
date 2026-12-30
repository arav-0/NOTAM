import React, { useState } from 'react';
import { api } from '../api/client.js';

export default function IntelligenceCentre() {
  const [dedups, setDedups] = useState([]);
  const [conflicts, setConflicts] = useState([]);

  return (
    <div className="space-y-6 text-xs">
      <div className="flex gap-3">
        <button
          onClick={() => api.deduplicate().then(setDedups)}
          className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 font-semibold text-white"
        >
          Run Deduplication
        </button>
        <button
          onClick={() => api.detectConflicts().then(setConflicts)}
          className="px-4 py-2 rounded-lg bg-amber-600 hover:bg-amber-500 font-semibold text-white"
        >
          Run Conflict Detection
        </button>
      </div>
      <div className="grid md:grid-cols-2 gap-6">
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-2">
          <h2 className="text-sm font-semibold text-white">Duplicate &amp; Lifecycle Groups</h2>
          {dedups.map((d) => (
            <div key={d.id} className="p-3 rounded bg-slate-950 border border-slate-800">
              <strong className="text-indigo-300">{d.relationship_type}</strong> · {d.notam_a_number} ↔ {d.notam_b_number}
              <p className="text-slate-300 mt-1">{d.explanation}</p>
            </div>
          ))}
        </div>
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-2">
          <h2 className="text-sm font-semibold text-white">Cross-NOTAM Conflicts</h2>
          {conflicts.map((c) => (
            <div key={c.id} className="p-3 rounded bg-slate-950 border border-amber-500/40">
              <strong className="text-amber-300">CONFLICT</strong> · {c.notam_a_number} vs {c.notam_b_number}
              <p className="text-slate-300 mt-1">{c.explanation}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
