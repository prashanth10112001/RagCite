// @vitest-environment jsdom

import {
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";

import {
  expect,
  it,
  vi,
} from "vitest";

import CitationViewer from "@/components/citation-viewer";
import { citation } from "../fixtures";

vi.mock("sonner", () => ({
  toast: {
    success: vi.fn(),
    error: vi.fn(),
  },
}));

it("renders an empty source viewer", () => {
  render(
    <CitationViewer
      source={null}
      onClose={vi.fn()}
    />,
  );

  expect(
    screen.getByText("Source viewer"),
  ).toBeInTheDocument();
});

it("renders source details", () => {
  render(
    <CitationViewer
      source={citation}
      onClose={vi.fn()}
    />,
  );

  expect(
    screen.getByText("postgresql.txt"),
  ).toBeInTheDocument();

  expect(
    screen.getByText(citation.content),
  ).toBeInTheDocument();

  expect(
    screen.getByText("0.9500"),
  ).toBeInTheDocument();

  expect(
    screen.getByText("Lines 1–1"),
  ).toBeInTheDocument();
});

it("handles missing semantic similarity", () => {
  render(
    <CitationViewer
      source={{
        ...citation,
        vector_score: null,
      }}
      onClose={vi.fn()}
    />,
  );

  expect(
    screen.getByText("Not available"),
  ).toBeInTheDocument();
});

it("closes the source viewer", () => {
  const onClose = vi.fn();

  render(
    <CitationViewer
      source={citation}
      onClose={onClose}
    />,
  );

  fireEvent.click(
    screen.getByRole("button", {
      name: "Close source viewer",
    }),
  );

  expect(onClose).toHaveBeenCalledOnce();
});

it("copies the retrieved excerpt", async () => {
  const writeText = vi.fn().mockResolvedValue(undefined);

  const original = Object.getOwnPropertyDescriptor(
    navigator,
    "clipboard",
  );

  Object.defineProperty(
    navigator,
    "clipboard",
    {
      configurable: true,
      value: { writeText },
    },
  );

  try {
    render(
      <CitationViewer
        source={citation}
        onClose={vi.fn()}
      />,
    );

    fireEvent.click(
      screen.getByRole("button", {
        name: "Copy source excerpt",
      }),
    );

    await waitFor(() => {
      expect(writeText).toHaveBeenCalledWith(
        citation.content,
      );
    });
  } finally {
    if (original) {
      Object.defineProperty(
        navigator,
        "clipboard",
        original,
      );
    } else {
      Reflect.deleteProperty(
        navigator,
        "clipboard",
      );
    }
  }
});