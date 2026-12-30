import React, { useEffect, useState } from 'react';
import { api } from '../api/client.js';

export default function NotamExplorer({ onIngested }) {
  const [rawText, setRawText] = useState(
    'A2050/26 NOTAMN\nQ) VIDF/QMRLC/IV/NBO/A /000/999/2834N07706E005\nA) VIDP B) 2611300400 C) 2611301100\nE) RWY 09/27 CLSD DUE TO WIP.'
  );
  const [preview, setPreview] = useState(null);
  const [notams, setNotams] = useState([]);
  const [search, setSearch] = useState('');

  async function loadNotams() {
    const data = await api.listNotams(search ? `?q=${encodeURIComponent(search)}` : '');
    setNotams(data);
  }

  useEffect(() => {
    loadNotams();
  }, [search]);

  async function handleUpload() {
    const fd = new FormData();
    fd.append('raw_text', rawText);
    await api.uploadNotams(fd);
    await loadNotams();
    onIngested?.();
  }

  return (
    <div className="grid md:grid-cols-2 gap-6 text-xs">
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
        <h2 className="text-sm font-semibold text-white">NOTAM Parser &amp; Upload</h2>
        <textarea
          rows={6}
          value={rawText}
          onChange={(e) => setRawText(e.target.value)}
          className="w-full bg-slate-950 border border-slate-700 rounded p-3 font-mono"
        />
        <div className="flex gap-2">
          <button
            onClick={() => api.parseNotam(rawText).then(setPreview)}
            className="px-3 py-1.5 rounded bg-slate-700 hover:bg-slate-600 text-white"
          >
            Parse Preview
          </button>
          <button
            onClick={handleUpload}
            className="px-3 py-1.5 rounded bg-sky-600 hover:bg-sky-500 text-white"
          >
            Save &amp; Ingest
          </button>
        </div>
        {preview && (
          <pre className="bg-slate-950 border border-slate-800 rounded p-3 text-emerald-300 overflow-x-auto max-h-60">
            {JSON.stringify(preview, null, 2)}
          </pre>
        )}
      </div>

      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
        <div className="flex justify-between items-center">
          <h2 className="text-sm font-semibold text-white">NOTAM Explorer</h2>
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search..."
            className="bg-slate-950 border border-slate-700 rounded px-2.5 py-1"
          />
        </div>
        <div className="space-y-2 max-h-96 overflow-y-auto">
          {notams.map((n) => (
            <div key={n.id} className="p-3 rounded bg-slate-950 border border-slate-800">
              <div className="flex justify-between font-semibold text-white">
                <span>{n.notam_number} · {n.location_code}</span>
                <span className="text-sky-300">{n.restriction_type} · {n.status}</span>
              </div>
              <p className="text-slate-300 mt-1">{n.decoded_text}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
