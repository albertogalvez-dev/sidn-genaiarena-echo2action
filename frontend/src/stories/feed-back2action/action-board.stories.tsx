import type { Meta, StoryObj } from "@storybook/nextjs-vite";

const Placeholder = () => null;

const meta = {
  title: "FeedBack2Action/ActionBoard",
  component: Placeholder,
} satisfies Meta<typeof Placeholder>;

export default meta;
export const Default: StoryObj<typeof meta> = {};
