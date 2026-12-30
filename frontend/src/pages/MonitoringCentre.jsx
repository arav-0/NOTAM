import React, { useEffect, useState } from 'react';
import { api } from '../api/client.js';

export default function MonitoringCentre({ flightId, onRefresh }) {
  const [alerts, setAlerts] = useState([]);

  async function loadAlerts() {
    const data = await api.listAlerts();
    setAlerts(data);
  }

  useEffect(() => {
    loadAlerts();
  }, []);

  return (
    <div className="space-y-6 text-xs">
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 flex flex-wrap justify-between items-center gap-3">
        <div>
          <h2 className="text-sm font-semibold text-white">Continuous Monitoring Centre</h2>
          <p className="text-slate-400">Monitor active flights and trigger live reanalysis when NOTAMs change.</p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => flightId && api.startMonitor(flightId)}
            className="px-3 py-1.5 rounded bg-emerald-600 hover:bg-emerald-500 text-white"
          >
            Start Monitoring
          </button>
          <button
            onClick={() => flightId && api.stopMonitor(flightId)}
            className="px-3 py-1.5 rounded bg-slate-700 hover:bg-slate-600 text-white"
          >
            Stop
          </button>
          <button
            onClick={async () => {
              await api.simulateNewNotam();
              await loadAlerts();
              onRefresh?.();
            }}
            className="px-3 py-1.5 rounded bg-rose-600 hover:bg-rose-500 text-white"
          >
            Simulate New Airspace NOTAM
          </button>
        </div>
      </div>

      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-2">
        <h3 className="text-sm font-semibold text-white">Alerts Feed</h3>
        {alerts.map((a) => (
          <div key={a.id} className="p-3 rounded bg-slate-950 border border-slate-800">
            <strong className="text-amber-300">{a.severity}</strong> · {a.alert_type} — {a.message}
          </div>
        ))}
      </div>
    </div>
  );
}
