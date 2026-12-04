import "@testing-library/jest-dom/vitest";

import {
  afterEach,
  vi,
} from "vitest";

import { cleanup } from "@testing-library/react";

afterEach(() => {
  if (typeof document !== "undefined") {
    cleanup();
  }

  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  vi.useRealTimers();
});