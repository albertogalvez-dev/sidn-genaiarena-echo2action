"use client";

import "leaflet/dist/leaflet.css";
import L from "leaflet";
import { useRouter } from "next/navigation";
import { MapContainer, Marker, Popup, TileLayer } from "react-leaflet";
import { Badge, severityTone } from "@/components/ui/badge";
import { GRANADA_CENTER } from "@/lib/fallback-data";
import {
  formatNumber,
  formatRating,
  severityLabelEs,
  topicLabelEs,
} from "@/lib/format";
import type { GranadaStore } from "@/lib/types";

const ORANGE_ICON = L.icon({
  iconUrl: "/map-markers/orange.png",
  iconSize: [38, 38],
  iconAnchor: [19, 38],
  popupAnchor: [0, -34],
});

const MASLIFE_ICON = L.icon({
  iconUrl: "/map-markers/maslife.png",
  iconSize: [38, 46],
  iconAnchor: [19, 46],
  popupAnchor: [0, -40],
});

function severityBucket(score: number | null | undefined) {
  if (!score || score <= 1.5) return "low";
  if (score <= 2.5) return "medium";
  if (score <= 3.5) return "high";
  return "critical";
}

function markerIcon(store: GranadaStore) {
  return store.marker_key === "orange" || store.store_family === "Orange"
    ? ORANGE_ICON
    : MASLIFE_ICON;
}

function familyLabel(store: GranadaStore) {
  return store.store_family ?? store.brand ?? "MASLIFE";
}

function locationLine(store: GranadaStore) {
  const parts = [store.address, store.city, store.province].filter(Boolean);
  return parts.join(", ");
}

export default function GranadaMapInner({ stores }: { stores: GranadaStore[] }) {
  const router = useRouter();

  return (
    <MapContainer
      center={GRANADA_CENTER}
      zoom={12}
      scrollWheelZoom={false}
      className="h-full w-full"
      style={{ borderRadius: "12px" }}
    >
      <TileLayer
        attribution='&copy; <a href="https://carto.com/attributions">CARTO</a>'
        url="https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png"
      />
      {stores.map((store) => {
        const bucket = severityBucket(store.avg_severity_score);
        return (
          <Marker
            key={store.store_id}
            position={[store.latitude, store.longitude]}
            icon={markerIcon(store)}
          >
            <Popup>
              <div className="flex min-w-[230px] flex-col gap-3">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-sm font-semibold text-[var(--foreground)]">
                      {store.store_name_display ?? store.name}
                    </p>
                    <p className="mt-1 text-xs leading-5 text-[var(--muted-foreground)]">
                      {locationLine(store) || "Dirección no disponible"}
                    </p>
                  </div>
                  <Badge tone="neutral" className="shrink-0">
                    {familyLabel(store)}
                  </Badge>
                </div>

                <div className="grid grid-cols-2 gap-x-3 gap-y-2 text-xs">
                  <Stat label="Reseñas" value={formatNumber(store.review_count)} />
                  <Stat label="Rating" value={formatRating(store.avg_rating)} />
                  <Stat
                    label="Severidad"
                    value={severityLabelEs(bucket)}
                    tone={severityTone(bucket)}
                  />
                  <Stat
                    label="Tema"
                    value={store.top_issue_label ?? topicLabelEs(store.top_issue)}
                  />
                </div>

                <div className="grid gap-2">
                  <button
                    type="button"
                    onClick={() =>
                      router.push(
                        `/stores/${encodeURIComponent(store.store_id)}?tab=reviews`,
                      )
                    }
                    className="inline-flex items-center justify-center rounded-md bg-[var(--accent)] px-3 py-2 text-xs font-medium text-white transition hover:bg-[var(--accent-strong)]"
                  >
                    Ver reseñas de esta tienda
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      router.push(
                        `/stores/${encodeURIComponent(store.store_id)}?tab=insights`,
                      )
                    }
                    className="inline-flex items-center justify-center rounded-md border border-[var(--border)] bg-[var(--card)] px-3 py-2 text-xs font-medium text-[var(--foreground)] transition hover:border-[var(--accent)] hover:bg-[var(--accent-soft)]"
                  >
                    Ver insights de esta tienda
                  </button>
                </div>
              </div>
            </Popup>
          </Marker>
        );
      })}
    </MapContainer>
  );
}

function Stat({
  label,
  value,
  tone,
}: {
  label: string;
  value: string;
  tone?: "critical" | "warning" | "success" | "info" | "neutral" | "accent";
}) {
  return (
    <div>
      <p className="text-[0.65rem] uppercase tracking-wider text-[var(--muted-foreground)]">
        {label}
      </p>
      {tone ? (
        <div className="mt-0.5">
          <Badge tone={tone}>{value}</Badge>
        </div>
      ) : (
        <p className="mt-0.5 font-medium text-[var(--foreground)]">{value}</p>
      )}
    </div>
  );
}
