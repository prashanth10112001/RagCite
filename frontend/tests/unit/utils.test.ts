import {
  describe,
  expect,
  it,
} from "vitest";

import {
  errorMessage,
  formatBytes,
  formatDate,
  sourceLocation,
} from "@/lib/utils";

describe("formatBytes", () => {
  it.each([
    [0, "0 B"],
    [100, "100 B"],
    [1023, "1023 B"],
    [1024, "1.0 KB"],
    [1536, "1.5 KB"],
    [1048576, "1.0 MB"],
    [1572864, "1.5 MB"],
  ])("formats %s bytes", (bytes, expected) => {
    expect(formatBytes(bytes)).toBe(expected);
  });
});

describe("formatDate", () => {
  it("formats a valid timestamp", () => {
    const value = "2026-12-04T10:00:00Z";

    expect(formatDate(value)).toBe(
      new Intl.DateTimeFormat("en-IN", {
        dateStyle: "medium",
        timeStyle: "short",
      }).format(new Date(value)),
    );
  });
});

describe("errorMessage", () => {
  it("preserves Error messages", () => {
    expect(
      errorMessage(new Error("Network failed")),
    ).toBe("Network failed");
  });

  it("handles unknown errors", () => {
    expect(errorMessage(null)).toBe(
      "An unexpected error occurred",
    );
  });

  it("handles string errors", () => {
    expect(errorMessage("raw error")).toBe(
      "An unexpected error occurred",
    );
  });
});

describe("sourceLocation", () => {
  it.each([
    [{ page: 3 }, "Page 3"],
    [{ line_start: 5 }, "Line 5"],
    [
      { line_start: 5, line_end: 10 },
      "Lines 5–10",
    ],
    [
      { heading: "Authentication" },
      "Authentication",
    ],
    [{ row: 4 }, "Row 4"],
    [{ paragraph: 2 }, "Paragraph 2"],
    [{}, "Document excerpt"],
    [
      {
        page: 2,
        line_start: 1,
        line_end: 5,
        heading: "Database",
      },
      "Page 2 · Lines 1–5 · Database",
    ],
  ])("formats source metadata", (metadata, expected) => {
    expect(sourceLocation(metadata)).toBe(expected);
  });
});