export function formatBytes(bytes: number) {
  if (bytes < 1024) {
    return `${bytes} B`;
  }

  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }

  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function formatDate(value: string) {
  return new Intl.DateTimeFormat("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

export function errorMessage(error: unknown) {
  return error instanceof Error
    ? error.message
    : "An unexpected error occurred";
}

export function sourceLocation(
  metadata: Record<string, unknown>,
): string {
  const parts: string[] = [];

  if (metadata.page != null) {
    parts.push(`Page ${metadata.page}`);
  }

  if (metadata.line_start != null) {
    parts.push(
      metadata.line_end != null
        ? `Lines ${metadata.line_start}–${metadata.line_end}`
        : `Line ${metadata.line_start}`,
    );
  }

  if (metadata.heading != null) {
    parts.push(String(metadata.heading));
  }

  if (metadata.row != null) {
    parts.push(`Row ${metadata.row}`);
  }

  if (metadata.paragraph != null) {
    parts.push(`Paragraph ${metadata.paragraph}`);
  }

  return parts.join(" · ") || "Document excerpt";
}