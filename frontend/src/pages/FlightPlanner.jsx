import React, { useState } from 'react';
import { api } from '../api/client.js';

export default function FlightPlanner({ onFlightCreated }) {
  const [form, setForm] = useState({
    flight_number: 'AI202',
    departure: 'VIDP',
    destination: 'VABB',
    departure_time: '2026-11-30T06:00:00Z',
    arrival_time: '2026-11-30T08:15:00Z',
    cruise_altitude_ft: 35000,
    route: 'VIDP SAM DOKET BPL BISET OPABA VABB',
  });
  const [analysis, setAnalysis] = useState(null);

  async function handleSubmit(e) {
    e.preventDefault();
    const flight = await api.createFlight({
      ...form,
      cruise_altitude_ft: Number(form.cruise_altitude_ft),
      route: form.route.split(/[\s,]+/).filter(Boolean),
    });
    const res = await api.analyseFlight(flight.id);
    setAnalysis(res);
    onFlightCreated?.(flight.id);
  }

  return (
    <div className="space-y-6">
      <form
        onSubmit={handleSubmit}
        className="bg-slate-900 border border-slate-800 rounded-xl p-6 max-w-3xl space-y-4 text-xs"
      >
        <h2 className="text-base font-semibold text-white">Flight Planner</h2>
        <div className="grid grid-cols-2 gap-4">
          <input
            value={form.flight_number}
            onChange={(e) => setForm({ ...form, flight_number: e.target.value })}
            placeholder="Flight Number"
            className="bg-slate-950 border border-slate-700 rounded px-3 py-2"
          />
          <input
            type="number"
            value={form.cruise_altitude_ft}
            onChange={(e) => setForm({ ...form, cruise_altitude_ft: e.target.value })}
            placeholder="Cruise Altitude (ft)"
            className="bg-slate-950 border border-slate-700 rounded px-3 py-2"
          />
          <input
            value={form.departure}
            onChange={(e) => setForm({ ...form, departure: e.target.value })}
            placeholder="Departure ICAO"
            className="bg-slate-950 border border-slate-700 rounded px-3 py-2"
          />
          <input
            value={form.destination}
            onChange={(e) => setForm({ ...form, destination: e.target.value })}
            placeholder="Destination ICAO"
            className="bg-slate-950 border border-slate-700 rounded px-3 py-2"
          />
          <input
            value={form.departure_time}
            onChange={(e) => setForm({ ...form, departure_time: e.target.value })}
            className="bg-slate-950 border border-slate-700 rounded px-3 py-2"
          />
          <input
            value={form.arrival_time}
            onChange={(e) => setForm({ ...form, arrival_time: e.target.value })}
            className="bg-slate-950 border border-slate-700 rounded px-3 py-2"
          />
        </div>
        <input
          value={form.route}
          onChange={(e) => setForm({ ...form, route: e.target.value })}
          className="w-full bg-slate-950 border border-slate-700 rounded px-3 py-2"
        />
        <button
          type="submit"
          className="px-4 py-2 rounded-lg bg-sky-600 hover:bg-sky-500 font-semibold text-white"
        >
          Analyse Flight
        </button>
      </form>

      {analysis && (
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-2 text-xs">
          <div className="font-semibold text-white">
            {analysis.flight_number}: {analysis.relevant_notams} relevant / {analysis.total_notams} total NOTAMs
          </div>
          {analysis.results.map((r) => (
            <div key={r.notam_id} className="p-3 rounded bg-slate-950 border border-slate-800">
              <strong className="text-sky-300">{r.priority}</strong> · {r.notam_number} — {r.explanation}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
