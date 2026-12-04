// @vitest-environment jsdom

import {
  fireEvent,
  render,
  screen,
} from "@testing-library/react";

import {
  expect,
  it,
  vi,
} from "vitest";

import MarkdownAnswer from "@/components/markdown-answer";

import { citation } from "../fixtures";

it("renders ordinary answer text", () => {
  render(
    <MarkdownAnswer
      content="PostgreSQL is a database."
      sources={[]}
      onCitation={vi.fn()}
    />,
  );

  expect(
    screen.getByText("PostgreSQL is a database."),
  ).toBeInTheDocument();
});

it("renders Markdown formatting", () => {
  render(
    <MarkdownAnswer
      content="**PostgreSQL** supports SQL."
      sources={[]}
      onCitation={vi.fn()}
    />,
  );

  expect(
    screen.getByText("PostgreSQL").tagName,
  ).toBe("STRONG");
});

it("opens a recognized citation", () => {
  const onCitation = vi.fn();

  render(
    <MarkdownAnswer
      content="PostgreSQL is a database [1]."
      sources={[citation]}
      onCitation={onCitation}
    />,
  );

  fireEvent.click(
    screen.getByRole("button", {
      name: "View source 1",
    }),
  );

  expect(onCitation).toHaveBeenCalledWith(citation);
});

it("does not activate unknown citations", () => {
  render(
    <MarkdownAnswer
      content="Unsupported reference [999]."
      sources={[citation]}
      onCitation={vi.fn()}
    />,
  );

  expect(
    screen.queryByRole("button", {
      name: "View source 999",
    }),
  ).not.toBeInTheDocument();
});

it("disables external links", () => {
  render(
    <MarkdownAnswer
      content="[External website](https://example.com)"
      sources={[]}
      onCitation={vi.fn()}
    />,
  );

  expect(
    screen.getByText("External website"),
  ).toBeInTheDocument();

  expect(
    screen.queryByRole("link"),
  ).not.toBeInTheDocument();
});

it("suppresses Markdown images", () => {
  const { container } = render(
    <MarkdownAnswer
      content="![External image](https://example.com/image.png)"
      sources={[]}
      onCitation={vi.fn()}
    />,
  );

  expect(
    container.querySelector("img"),
  ).toBeNull();
});

it("does not render raw HTML elements", () => {
  const { container } = render(
    <MarkdownAnswer
      content={'<iframe src="https://example.com"></iframe>'}
      sources={[]}
      onCitation={vi.fn()}
    />,
  );

  expect(
    container.querySelector("iframe"),
  ).toBeNull();
});

it("renders multiple citation buttons", () => {
  render(
    <MarkdownAnswer
      content="Supported answer [1][2]."
      sources={[
        citation,
        {
          ...citation,
          index: 2,
          filename: "second.txt",
        },
      ]}
      onCitation={vi.fn()}
    />,
  );

  expect(
    screen.getByRole("button", {
      name: "View source 1",
    }),
  ).toBeInTheDocument();

  expect(
    screen.getByRole("button", {
      name: "View source 2",
    }),
  ).toBeInTheDocument();
});