import React, { useEffect, useState } from 'react';
import { Circle, CircleMarker, MapContainer, Polyline, Popup, TileLayer } from 'react-leaflet';
import { api } from '../api/client.js';

const COLOR_BY_PRIORITY = {
  CRITICAL: '#f43f5e',
  HIGH: '#fb923c',
  MODERATE: '#facc15',
  LOW: '#64748b',
};

export default function GeospatialIntelligence({ flightId }) {
  const [mapData, setMapData] = useState(null);

  useEffect(() => {
    if (!flightId) return;
    api.getFlightMap(flightId).then(setMapData).catch(() => {});
  }, [flightId]);

  if (!flightId) {
    return <p className="text-xs text-slate-400">Select or create a flight first.</p>;
  }

  return (
    <div className="space-y-4">
      <h2 className="text-base font-semibold text-white">Geospatial Route &amp; NOTAM Map</h2>
      <div className="h-[520px] rounded-xl overflow-hidden border border-slate-800">
        <MapContainer center={[23.5, 76.0]} zoom={5} className="h-full w-full">
          <TileLayer
            attribution="&copy; OpenStreetMap &copy; CARTO"
            url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
          />
          {mapData?.route_coordinates?.length >= 2 && (
            <Polyline positions={mapData.route_coordinates} color="#38bdf8" weight={3} />
          )}
          {mapData?.waypoints?.map((wp) => (
            <CircleMarker
              key={wp.sequence_no}
              center={[wp.latitude, wp.longitude]}
              radius={5}
              color="#e0f2fe"
              fillColor="#0284c7"
              fillOpacity={0.9}
            >
              <Popup>
                <strong>{wp.waypoint_code}</strong> ({wp.altitude_ft} ft)
              </Popup>
            </CircleMarker>
          ))}
          {mapData?.notam_overlays?.map((n) => {
            const color =
              n.spatial_overlap && n.temporal_overlap && n.status === 'ACTIVE'
                ? COLOR_BY_PRIORITY[n.priority] || '#64748b'
                : '#475569';
            return (
              <Circle
                key={n.notam_id}
                center={[n.center_lat, n.center_lon]}
                radius={(n.radius_nm || 5) * 1852}
                pathOptions={{ color, fillColor: color, fillOpacity: n.spatial_overlap ? 0.25 : 0.08 }}
              >
                <Popup>
                  <strong>{n.notam_number}</strong> ({n.location_code})<br />
                  {n.priority} · {n.category}
                </Popup>
              </Circle>
            );
          })}
        </MapContainer>
      </div>
    </div>
  );
}
