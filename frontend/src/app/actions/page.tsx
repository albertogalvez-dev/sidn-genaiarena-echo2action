import { redirect } from "next/navigation";

/**
 * La antigua ruta `/actions` se fusiona con Insights (§6.4 del plan).
 * Mantenemos este archivo únicamente para redirigir a cualquier
 * enlace viejo que llegue aquí.
 */
export default function LegacyActionsRedirect() {
  redirect("/insights");
}
