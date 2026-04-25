"use client";

import dynamic from "next/dynamic";
import Image from "next/image";
import { useEffect, useState } from "react";
import { getStoresGranada } from "@/lib/api";
import { useAppStore } from "@/lib/store";
import { ErrorCard, Skeleton } from "@/components/ui/states";
import type { GranadaStore } from "@/lib/types";

/**
 * Wrapper para el mapa de Granada del Overview.
 * react-leaflet requiere `window`, por eso montamos el MapContainer
 * con `dynamic(..., { ssr: false })`.
 */
const GranadaMapInner = dynamic(() => import("./granada-map-inner"), {
  ssr: false,
  loading: () => <Skeleton className="h-full w-full" />,
});

export function GranadaMap() {
  const { channel, retailFamily } = useAppStore();
  const [stores, setStores] = useState<GranadaStore[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const isOnline = channel === "online";

  useEffect(() => {
    if (isOnline) {
      setStores([]);
      setLoading(false);
      setError(null);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);
    getStoresGranada(channel === "physical_store" ? retailFamily : "all")
      .then((items) => {
        if (!cancelled) setStores(items);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [channel, isOnline, retailFamily]);

  if (isOnline) {
    return (
      <div className="card-muted px-5 py-5">
        <p className="eyebrow">Mapa de Granada</p>
        <p className="mt-1 text-sm text-[var(--muted-foreground)]">
          El canal Online agrupa Trustpilot y Google Play. Para ver tiendas y
          reseñas de Google Reviews, cambia el canal a Tiendas físicas.
        </p>
      </div>
    );
  }

  return (
    <div className="card-surface overflow-hidden">
      <div className="flex items-center justify-between gap-4 border-b border-[var(--border)] px-4 py-3">
        <div>
          <p className="eyebrow">Mapa de Granada</p>
          <p className="text-sm text-[var(--muted-foreground)]">
            Red comercial visible y acceso directo a las reseñas de cada tienda.
          </p>
        </div>
        <MapLegend />
      </div>
      <div className="h-[400px] w-full">
        {loading ? (
          <Skeleton className="h-full w-full" />
        ) : error ? (
          <div className="p-4">
            <ErrorCard
              message={error}
              onRetry={() => {
                setLoading(true);
                setError(null);
                getStoresGranada(channel === "physical_store" ? retailFamily : "all")
                  .then((items) => setStores(items))
                  .catch((err) => setError(err.message))
                  .finally(() => setLoading(false));
              }}
            />
          </div>
        ) : (
          <GranadaMapInner stores={stores} />
        )}
      </div>
    </div>
  );
}

function MapLegend() {
  return (
    <div className="hidden items-center gap-4 text-[0.72rem] text-[var(--muted-foreground)] md:flex">
      <LegendItem
        src="/map-markers/maslife.png"
        alt="Logo de MASLIFE"
        label="MASLIFE"
      />
      <LegendItem
        src="/map-markers/orange.png"
        alt="Logo de Orange"
        label="Orange"
      />
    </div>
  );
}

function LegendItem({
  src,
  alt,
  label,
}: {
  src: string;
  alt: string;
  label: string;
}) {
  return (
    <span className="inline-flex items-center gap-2">
      <span className="inline-flex h-7 w-7 items-center justify-center overflow-hidden rounded-full bg-white shadow-[0_1px_4px_rgba(0,0,0,0.12)]">
        <Image
          src={src}
          alt={alt}
          width={26}
          height={26}
          className="h-auto w-auto max-h-6 max-w-6"
        />
      </span>
      {label}
    </span>
  );
}
