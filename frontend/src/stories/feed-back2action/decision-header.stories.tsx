import type { Meta, StoryObj } from "@storybook/nextjs-vite";

// DecisionHeader ahora consume datos reales del backend. Storybook queda
// temporalmente sin historia hasta que montemos mocks SSE + MSW.
const Placeholder = () => null;

const meta = {
  title: "FeedBack2Action/DecisionHeader",
  component: Placeholder,
} satisfies Meta<typeof Placeholder>;

export default meta;
export const Default: StoryObj<typeof meta> = {};
