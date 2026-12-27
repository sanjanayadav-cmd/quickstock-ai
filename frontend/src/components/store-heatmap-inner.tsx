"use client";

import "leaflet/dist/leaflet.css";
import { CircleMarker, MapContainer, Popup, TileLayer } from "react-leaflet";
import type { StoreSpec } from "@/lib/api";

export default function StoreHeatmapInner({
  stores,
  selectedStore,
  onSelectStore,
}: {
  stores: StoreSpec[];
  selectedStore: string;
  onSelectStore: (storeId: string) => void;
}) {
  return (
    <MapContainer
      center={[19.5, 77.2]}
      zoom={5}
      scrollWheelZoom={false}
      style={{ height: "280px", width: "100%", borderRadius: "1rem" }}
    >
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      {stores.map((s) => {
        const isActive = s.store_id === selectedStore;
        const isDarkStore = s.store_type === "dark_store";
        const color = isActive ? "#06b6d4" : isDarkStore ? "#8b5cf6" : "#f59e0b";
        const radius = Math.round(8 + s.demand_scale * 7 + (isActive ? 4 : 0));
        return (
          <CircleMarker
            key={s.store_id}
            center={[s.lat, s.lon]}
            radius={radius}
            pathOptions={{
              color,
              fillColor: color,
              fillOpacity: isActive ? 0.65 : 0.35,
              weight: isActive ? 3 : 1.5,
            }}
            eventHandlers={{
              click: () => onSelectStore(s.store_id),
            }}
          >
            <Popup>
              <div className="text-xs leading-relaxed">
                <p className="font-semibold">{s.name}</p>
                <p className="text-slate-400">
                  {s.area}, {s.city} · {isDarkStore ? "Dark Store (24/7)" : "Kirana"}
                </p>
                <p className="mt-1 font-mono">Demand Index: {(s.demand_scale * 100).toFixed(0)}%</p>
              </div>
            </Popup>
          </CircleMarker>
        );
      })}
    </MapContainer>
  );
}
