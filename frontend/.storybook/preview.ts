import React from "react";
import type { Preview } from "@storybook/nextjs-vite";
import "../src/app/globals.css";

const preview: Preview = {
  decorators: [
    (Story) =>
      React.createElement(
        "div",
        {
          className:
            "min-h-screen bg-[var(--background)] p-6 text-[var(--foreground)]",
        },
        React.createElement(Story),
      ),
  ],
  parameters: {
    backgrounds: {
      default: "workspace",
      values: [{ name: "workspace", value: "#0d1114" }],
    },
    controls: {
      matchers: {
        color: /(background|color)$/i,
        date: /Date$/i,
      },
    },

    a11y: {
      test: "todo",
    },
  },
};

export default preview;
