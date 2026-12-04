import {
  test,
  expect,
  type Page,
} from "@playwright/test";

import { randomUUID } from "node:crypto";

async function login(page: Page) {
  await page.goto("/login");

  await page.getByLabel(
    "Email address",
  ).fill("browser@example.com");

  await page.getByLabel(
    "Password",
    { exact: true },
  ).fill("browser-test-password");

  await page.getByRole("button", {
    name: "Sign in",
  }).click();

  await expect(page).toHaveURL(/\/workspaces$/);

  await expect(
    page.getByRole("heading", {
      name: "Your workspaces",
    }),
  ).toBeVisible();
}

async function createWorkspace(page: Page) {
  const name = `Browser test ${randomUUID()}`;

  await page.getByRole("button", {
    name: "New workspace",
  }).click();

  await page.getByLabel(
    "Workspace name",
  ).fill(name);

  await page.getByRole("button", {
    name: "Create",
    exact: true,
  }).click();

  const card = page.locator("article").filter({
    has: page.getByRole("heading", {
      name,
      exact: true,
    }),
  });

  await expect(card).toBeVisible();

  await card.getByRole("link", {
    name: "Open workspace",
  }).click();

  await expect(page).toHaveURL(
    /\/workspaces\/[^/]+\/documents$/,
  );

  return name;
}

async function uploadDocument(page: Page) {
  await page.locator(
    'input[type="file"]',
  ).setInputFiles({
    name: "database.txt",
    mimeType: "text/plain",
    buffer: Buffer.from(
      "PostgreSQL is a relational database.",
    ),
  });

  await expect(
    page.getByText("database.txt", {
      exact: true,
    }),
  ).toBeVisible();

  await expect(
    page.getByRole("link", {
      name: "Ask your documents",
    }),
  ).toBeVisible();
}

test("redirects unauthenticated users", async ({ page }) => {
  await page.goto("/workspaces");

  await expect(page).toHaveURL(/\/login$/);
});

test("logs in with an HttpOnly cookie", async ({
  page,
  context,
}) => {
  await login(page);

  const cookies = await context.cookies();

  const cookie = cookies.find(
    (item) => item.name === "ragcite_session",
  );

  expect(cookie?.httpOnly).toBe(true);
  expect(cookie?.sameSite).toBe("Strict");

  expect(
    await page.evaluate(() => document.cookie),
  ).not.toContain("ragcite_session");
});

test("displays invalid login errors", async ({ page }) => {
  await page.goto("/login");

  await page.getByLabel(
    "Email address",
  ).fill("browser@example.com");

  await page.getByLabel(
    "Password",
    { exact: true },
  ).fill("incorrect-password");

  await page.getByRole("button", {
    name: "Sign in",
  }).click();

  const errorAlert = page
  .getByRole("alert")
  .filter({
    hasText: /^Invalid credentials$/,
  });

await expect(errorAlert).toBeVisible();

await expect(errorAlert).toHaveText(
  "Invalid credentials",
);

  await expect(page).toHaveURL(/\/login$/);
});

test("registers and signs in", async ({ page }) => {
  await page.goto("/register");

  await page.getByLabel(
    "Email address",
  ).fill("new-browser@example.com");

  await page.getByLabel(
    "Password",
    { exact: true },
  ).fill("browser-test-password");

  await page.getByRole("button", {
    name: "Create account",
  }).click();

  await expect(page).toHaveURL(/\/workspaces$/);
});

test("logs out and removes the session", async ({
  page,
  context,
}) => {
  await login(page);

  await page.getByRole("button", {
    name: "Sign out",
  }).click();

  await expect(page).toHaveURL(/\/login$/);

  expect(
    (await context.cookies()).some(
      (cookie) =>
        cookie.name === "ragcite_session",
    ),
  ).toBe(false);
});

test("creates and opens a workspace", async ({ page }) => {
  await login(page);
  await createWorkspace(page);

  await expect(
    page.getByRole("heading", {
      name: "Documents",
      exact: true,
    }),
  ).toBeVisible();
});

test("uploads a document and displays its ready state", async ({
  page,
}) => {
  await login(page);
  await createWorkspace(page);
  await uploadDocument(page);

  await expect(
    page.getByRole("button", {
      name: "Delete database.txt",
    }),
  ).toBeEnabled();
});

test("streams an answer and opens its citation", async ({
  page,
}) => {
  await login(page);
  await createWorkspace(page);
  await uploadDocument(page);

  await page.getByRole("link", {
    name: "Ask your documents",
  }).click();

  await expect(page).toHaveURL(/\/chat$/);

  await page.getByPlaceholder(
    "Ask your documents...",
  ).fill("What is PostgreSQL?");

  await page.getByRole("button", {
    name: "Send question",
  }).click();

  await expect(
    page.getByRole("button", {
      name: "View source 1",
    }),
  ).toBeVisible();

  await page.getByRole("button", {
    name: "View source 1",
  }).click();

  await expect(
    page.getByRole("heading", {
      name: "Source 1",
      exact: true,
    }),
  ).toBeVisible();

  await expect(
    page.getByText(
      "PostgreSQL is a relational database.",
      { exact: true },
    ),
  ).toBeVisible();

  await expect(
    page.getByText("0.9500", {
      exact: true,
    }),
  ).toBeVisible();
});

test("reopens persisted conversation history", async ({
  page,
}) => {
  await login(page);
  await createWorkspace(page);
  await uploadDocument(page);

  await page.getByRole("link", {
    name: "Ask your documents",
  }).click();

  await page.getByPlaceholder(
    "Ask your documents...",
  ).fill("What is PostgreSQL?");

  await page.getByRole("button", {
    name: "Send question",
  }).click();

  await expect(
    page.getByRole("button", {
      name: "View source 1",
    }),
  ).toBeVisible();

  await page.reload();

  await page.getByRole("button", {
    name: "What is PostgreSQL?",
    exact: true,
  }).click();

  await expect(
    page.getByRole("button", {
      name: "View source 1",
    }),
  ).toBeVisible();
});

test("deletes a document", async ({ page }) => {
  await login(page);
  await createWorkspace(page);
  await uploadDocument(page);

  page.once("dialog", (dialog) => dialog.accept());

  await page.getByRole("button", {
    name: "Delete database.txt",
  }).click();

  await expect(
    page.getByText("No documents uploaded yet."),
  ).toBeVisible();
});

test("deletes a workspace", async ({ page }) => {
  await login(page);

  const name = await createWorkspace(page);

  await page.getByRole("link", {
    name: "All workspaces",
  }).click();

  await expect(
    page.getByRole("heading", {
      name,
      exact: true,
    }),
  ).toBeVisible();

  page.once("dialog", (dialog) => dialog.accept());

  await page.getByRole("button", {
    name: `Delete ${name}`,
    exact: true,
  }).click();

  await expect(
    page.getByRole("heading", {
      name,
      exact: true,
    }),
  ).not.toBeVisible();
});