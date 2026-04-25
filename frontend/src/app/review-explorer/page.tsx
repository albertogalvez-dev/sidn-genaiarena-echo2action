import { Suspense } from "react";
import { ReviewExplorerSurface } from "@/components/review-explorer-surface";
import { SectionHeading } from "@/components/section-heading";
import { TopContextBar } from "@/components/top-context-bar";
import { Skeleton } from "@/components/ui/states";

/**
 * Pantalla 3 — Review Explorer (§6.5).
 * Tabla densa con filtros + buscador + drawer lateral con
 * "Generar respuesta pública con IA".
 */
export default function ReviewExplorerPage() {
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-6">
      <TopContextBar />
      <SectionHeading
        eyebrow="Explorer"
        title="Inspecciona cualquier reseña con todos sus labels"
        copy="Filtros rápidos, drawer lateral con evidencia completa y generación de respuesta pública con Vertex AI al momento."
      />
      <Suspense fallback={<Skeleton className="h-[400px] w-full" />}>
        <ReviewExplorerSurface />
      </Suspense>
    </div>
  );
}
