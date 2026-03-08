'use client';

import { useEffect, useRef } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { VehicleLocation } from '@/lib/api';

const STATUS_COLORS: Record<string, string> = {
  available: '#22c55e',
  assigned: '#8b5cf6',
  in_service: '#3b82f6',
  charging: '#eab308',
  maintenance: '#f97316',
  out_of_service: '#ef4444',
};

function createVehicleIcon(status: string, isSelected: boolean) {
  const color = STATUS_COLORS[status] || '#6b7280';
  const size = isSelected ? 20 : 12;
  const border = isSelected ? '3px solid white' : `2px solid ${color}`;
  const shadow = isSelected ? `0 0 16px ${color}88, 0 2px 6px rgba(0,0,0,0.4)` : `0 0 8px ${color}66, 0 1px 3px rgba(0,0,0,0.3)`;

  return L.divIcon({
    className: 'custom-vehicle-marker',
    html: `<div style="
      width: ${size}px;
      height: ${size}px;
      border-radius: 50%;
      background: ${color};
      border: ${border};
      box-shadow: ${shadow};
      transition: all 0.3s ease;
    "></div>`,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
  });
}

interface FleetMapProps {
  vehicles: VehicleLocation[];
  selectedId: number | null;
  onSelect: (id: number | null) => void;
}

export default function FleetMap({ vehicles, selectedId, onSelect }: FleetMapProps) {
  const mapRef = useRef<L.Map | null>(null);
  const markersRef = useRef<Map<number, L.Marker>>(new Map());
  const containerRef = useRef<HTMLDivElement>(null);

  // Keep onSelect in ref so marker click handlers never go stale
  const onSelectRef = useRef(onSelect);
  onSelectRef.current = onSelect;

  // ── Effect 1: Initialize map ONCE ──
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = L.map(containerRef.current, {
      zoomControl: true,
      attributionControl: false,
    }).setView([9.0579, 7.4951], 12); // Abuja center

    L.tileLayer('https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png', {
      maxZoom: 19,
    }).addTo(map);

    mapRef.current = map;

    // Leaflet needs a resize kick after dynamic import renders the container
    setTimeout(() => map.invalidateSize(), 200);

    return () => {
      map.remove();
      mapRef.current = null;
      markersRef.current.clear();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // ── Effect 2: Sync markers on EVERY data/selection change ──
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (!vehicles || vehicles.length === 0) return;

    const incomingIds = new Set(vehicles.map((v) => v.vehicle_id));

    // Remove markers that are no longer in the data
    markersRef.current.forEach((marker, id) => {
      if (!incomingIds.has(id)) {
        marker.remove();
        markersRef.current.delete(id);
      }
    });

    // Add or update each vehicle
    vehicles.forEach((v) => {
      const existing = markersRef.current.get(v.vehicle_id);
      const isSelected = v.vehicle_id === selectedId;
      const icon = createVehicleIcon(v.status, isSelected);

      if (existing) {
        existing.setLatLng([v.latitude, v.longitude]);
        existing.setIcon(icon);
      } else {
        const vehicleId = v.vehicle_id; // capture for closure

        const marker = L.marker([v.latitude, v.longitude], { icon })
          .addTo(map)
          .on('click', () => {
            onSelectRef.current(vehicleId);
          });

        const popupContent = `
          <div style="font-family: 'IBM Plex Sans', sans-serif; min-width: 160px;">
            <div style="font-weight: 700; font-size: 13px; margin-bottom: 4px;">${v.plate_number}</div>
            <div style="font-size: 11px; color: #94a3b8; margin-bottom: 6px;">${v.make} ${v.model}</div>
            <div style="display: flex; justify-content: space-between; font-size: 11px; margin-bottom: 2px;">
              <span style="color: #64748b;">SoC</span>
              <span style="color: ${(v.soc_percent ?? 0) > 30 ? '#22c55e' : '#ef4444'}; font-family: monospace;">
                ${v.soc_percent ?? '—'}%
              </span>
            </div>
            <div style="display: flex; justify-content: space-between; font-size: 11px; margin-bottom: 2px;">
              <span style="color: #64748b;">Speed</span>
              <span style="font-family: monospace;">${v.speed_kmh ?? 0} km/h</span>
            </div>
            ${v.driver_name ? `
              <div style="display: flex; justify-content: space-between; font-size: 11px;">
                <span style="color: #64748b;">Driver</span>
                <span>${v.driver_name}</span>
              </div>
            ` : ''}
          </div>
        `;
        marker.bindPopup(popupContent, { closeButton: false, offset: [0, -8] });
        markersRef.current.set(v.vehicle_id, marker);
      }
    });

    // Pan to selected vehicle
    if (selectedId) {
      const sv = vehicles.find((v) => v.vehicle_id === selectedId);
      if (sv) {
        map.panTo([sv.latitude, sv.longitude], { animate: true });
        markersRef.current.get(selectedId)?.openPopup();
      }
    }
  }, [vehicles, selectedId]);

  return (
    <div ref={containerRef} className="w-full h-full" style={{ minHeight: 400 }} />
  );
}
