import React, { useEffect, useState } from 'react';
import { api } from './api/client.js';
import OverviewDashboard from './pages/OverviewDashboard.jsx';
import FlightPlanner from './pages/FlightPlanner.jsx';
import GeospatialIntelligence from './pages/GeospatialIntelligence.jsx';
import NotamExplorer from './pages/NotamExplorer.jsx';
import IntelligenceCentre from './pages/IntelligenceCentre.jsx';
import MonitoringCentre from './pages/MonitoringCentre.jsx';

const TABS = [
  { id: 'overview', label: '1. Overview Dashboard' },
  { id: 'planner', label: '2. Flight Planner' },
  { id: 'map', label: '3. Geospatial Intelligence' },
  { id: 'explorer', label: '4. NOTAM Explorer' },
  { id: 'intelligence', label: '5. Intelligence Centre' },
  { id: 'monitoring', label: '6. Monitoring Centre' },
];

export default function App() {
  const [activeTab, setActiveTab] = useState('overview');
  const [health, setHealth] = useState(null);
  const [flights, setFlights] = useState([]);
  const [selectedFlightId, setSelectedFlightId] = useState('');
  const [statusMsg, setStatusMsg] = useState('');

  async function refreshCore() {
    try {
      const [h, f] = await Promise.all([api.health(), api.listFlights()]);
      setHealth(h);
      setFlights(f);
      if (f.length > 0 && !selectedFlightId) {
        setSelectedFlightId(f[0].id);
      }
    } catch (err) {
      setStatusMsg(err.message);
    }
  }

  useEffect(() => {
    refreshCore();
  }, []);

  async function handleBootstrapDemo() {
    setStatusMsg('Loading Delhi–Mumbai AI202 demo scenario...');
    const res = await api.bootstrapDemo();
    setSelectedFlightId(res.flight.id);
    await refreshCore();
    setStatusMsg(`Loaded ${res.notams_loaded} NOTAMs and analysed ${res.flight.flight_number}`);
  }

  return (
    <div className="min-h-screen flex flex-col bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/90 sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-4 py-3 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-base font-bold text-white">NOTAM Intelligence</h1>
            <p className="text-xs text-slate-400">
              Context-Aware NOTAM Intelligence &amp; Flight Operational Impact System
            </p>
          </div>
          <div className="flex items-center gap-3">
            {statusMsg && <span className="text-xs text-sky-300">{statusMsg}</span>}
            <button
              onClick={handleBootstrapDemo}
              className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-xs font-medium text-white"
            >
              Load Delhi–Mumbai Demo (AI202)
            </button>
          </div>
        </div>
        <nav className="max-w-7xl mx-auto px-4 pb-2 flex gap-1 overflow-x-auto text-xs font-medium">
          {TABS.map((t) => (
            <button
              key={t.id}
              onClick={() => setActiveTab(t.id)}
              className={`px-3 py-1.5 rounded-md transition ${
                activeTab === t.id
                  ? 'bg-sky-600 text-white'
                  : 'text-slate-300 hover:bg-slate-800'
              }`}
            >
              {t.label}
            </button>
          ))}
        </nav>
      </header>

      <main className="max-w-7xl w-full mx-auto px-4 py-6 flex-1">
        {activeTab === 'overview' && (
          <OverviewDashboard
            health={health}
            flights={flights}
            selectedFlightId={selectedFlightId}
            onSelectFlight={setSelectedFlightId}
          />
        )}
        {activeTab === 'planner' && (
          <FlightPlanner
            onFlightCreated={(fid) => {
              setSelectedFlightId(fid);
              refreshCore();
            }}
          />
        )}
        {activeTab === 'map' && (
          <GeospatialIntelligence flightId={selectedFlightId} />
        )}
        {activeTab === 'explorer' && (
          <NotamExplorer onIngested={refreshCore} />
        )}
        {activeTab === 'intelligence' && <IntelligenceCentre />}
        {activeTab === 'monitoring' && (
          <MonitoringCentre flightId={selectedFlightId} onRefresh={refreshCore} />
        )}
      </main>
    </div>
  );
}
