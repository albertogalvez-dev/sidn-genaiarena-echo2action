import { DecisionHeader } from "@/components/decision-header";
import { GranadaMap } from "@/components/granada-map";
import { MetricRibbon } from "@/components/metric-ribbon";
import { SectionHeading } from "@/components/section-heading";
import { TopContextBar } from "@/components/top-context-bar";
import { TrendChart } from "@/components/trend-chart";

/**
 * Pantalla 1 — Overview (§6.3).
 * Entrada del producto: un golpe de vista del estado del feedback
 * y la mayor fricción del periodo.
 */
export default function OverviewPage() {
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-6">
      <TopContextBar />
      <DecisionHeader />
      <MetricRibbon />
      <GranadaMap />
      <section className="card-surface px-5 py-5">
        <SectionHeading
          eyebrow="Evolución"
          title="Ratio de sentimiento por semana"
          copy="Positivas, neutras y negativas acumuladas en la ventana seleccionada."
        />
        <div className="mt-5">
          <TrendChart />
        </div>
      </section>
    </div>
  );
}
