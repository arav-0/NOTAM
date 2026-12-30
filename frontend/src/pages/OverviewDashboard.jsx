import React, { useEffect, useState } from 'react';
import { api } from '../api/client.js';

export default function OverviewDashboard({
  health,
  flights,
  selectedFlightId,
  onSelectFlight,
}) {
  const [risk, setRisk] = useState(null);
  const [evalData, setEvalData] = useState(null);

  useEffect(() => {
    if (!selectedFlightId) return;
    api.getFlightRisk(selectedFlightId).then(setRisk).catch(() => {});
  }, [selectedFlightId]);

  const summary = risk?.summary || {};
  const relevantCount =
    (summary.CRITICAL || 0) +
    (summary.HIGH || 0) +
    (summary.MODERATE || 0) +
    (summary.LOW || 0);

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
          <div className="text-xs text-slate-400">Total NOTAMs</div>
          <div className="text-2xl font-bold text-white mt-1">
            {health?.counts?.notams ?? 0}
          </div>
        </div>
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
          <div className="text-xs text-slate-400">Relevant to Flight</div>
          <div className="text-2xl font-bold text-sky-400 mt-1">{relevantCount}</div>
        </div>
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
          <div className="text-xs text-slate-400">Critical / High</div>
          <div className="text-2xl font-bold text-rose-400 mt-1">
            {summary.CRITICAL || 0} / {summary.HIGH || 0}
          </div>
        </div>
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
          <div className="text-xs text-slate-400">Unread Alerts</div>
          <div className="text-2xl font-bold text-emerald-400 mt-1">
            {health?.counts?.unread_alerts ?? 0}
          </div>
        </div>
      </div>

      <div className="grid md:grid-cols-2 gap-6">
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">Active Flight Briefing</h2>
            <select
              value={selectedFlightId}
              onChange={(e) => onSelectFlight(e.target.value)}
              className="bg-slate-950 border border-slate-700 rounded px-2 py-1 text-xs"
            >
              {flights.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.flight_number} ({f.departure_icao} → {f.destination_icao})
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-2 max-h-80 overflow-y-auto text-xs">
            {(risk?.top_risks || []).map((r) => (
              <div key={r.id} className="p-3 rounded-lg bg-slate-950 border border-slate-800">
                <div className="flex justify-between font-semibold text-white">
                  <span>{r.notam_number} · {r.location_code}</span>
                  <span className="text-sky-400">{r.priority}</span>
                </div>
                <p className="text-slate-300 mt-1">{r.explanation}</p>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">330-NOTAM Benchmark</h2>
            <button
              onClick={() => api.runEvaluation().then(setEvalData)}
              className="px-3 py-1 rounded bg-indigo-600 hover:bg-indigo-500 text-xs text-white"
            >
              Run Evaluation
            </button>
          </div>
          {evalData && (
            <pre className="text-xs text-emerald-300 bg-slate-950 p-3 rounded border border-slate-800 overflow-x-auto">
              {JSON.stringify(evalData, null, 2)}
            </pre>
          )}
        </div>
      </div>
    </div>
  );
}
