# Echo2Action Frontend

Frontend de la hackathon para convertir feedback de clientes en decisiones accionables para negocio.

## Stack

- Next.js 16
- React 19
- Tailwind CSS 4
- Radix UI
- Motion
- Storybook

## Pantallas incluidas

- `Resumen`: lectura ejecutiva compacta para abrir la app.
- `Hallazgos`: clusters, heatmap y tendencia de fricciones.
- `Acciones`: backlog priorizado con evidencia que justifica cada movimiento.
- `Explorador`: vista filtrable de resenas y registros de feedback.

## Arranque local

```bash
npm install
npm run dev
```

La app queda disponible en [http://localhost:3000](http://localhost:3000).

## Comandos utiles

```bash
npm run lint
npm run build
npm run storybook
```

## Estructura

- `src/app`: rutas principales del dashboard.
- `src/components`: bloques visuales reutilizables.
- `src/lib/mock-data.ts`: mocks y contexto de negocio para la v1.
- `.storybook`: configuracion de Storybook para revisar componentes aislados.

## Notas

- La v1 trabaja solo con mocks locales.
