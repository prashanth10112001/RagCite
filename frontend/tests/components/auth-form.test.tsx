// @vitest-environment jsdom

import {
  render,
  screen,
  waitFor,
} from "@testing-library/react";

import userEvent from "@testing-library/user-event";

import {
  beforeEach,
  expect,
  it,
  vi,
} from "vitest";

const mocks = vi.hoisted(() => ({
  login: vi.fn(),
  register: vi.fn(),
  replace: vi.fn(),
  refresh: vi.fn(),
}));

vi.mock("@/lib/api", () => ({
  api: {
    login: mocks.login,
    register: mocks.register,
  },
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    replace: mocks.replace,
    refresh: mocks.refresh,
  }),
}));

import AuthForm from "@/components/auth-form";

beforeEach(() => {
  mocks.login.mockReset();
  mocks.register.mockReset();

  mocks.login.mockResolvedValue(undefined);
  mocks.register.mockResolvedValue(undefined);
});

async function fillCredentials() {
  const user = userEvent.setup();

  await user.type(
    screen.getByLabelText("Email address"),
    "test@example.com",
  );

  await user.type(
    screen.getByLabelText("Password", {
      exact: true,
    }),
    "test-password",
  );

  return user;
}

it("renders the login form", () => {
  render(<AuthForm mode="login" />);

  expect(
    screen.getByRole("heading", {
      name: "Welcome back",
    }),
  ).toBeInTheDocument();
});

it("renders the registration form", () => {
  render(<AuthForm mode="register" />);

  expect(
    screen.getByText("Minimum 8 characters."),
  ).toBeInTheDocument();

  expect(
    screen.getByLabelText("Password", {
      exact: true,
    }),
  ).toHaveAttribute("minlength", "8");
});

it("toggles password visibility", async () => {
  render(<AuthForm mode="login" />);

  const password = screen.getByLabelText(
    "Password",
    { exact: true },
  );

  expect(password).toHaveAttribute(
    "type",
    "password",
  );

  const user = userEvent.setup();

  await user.click(
    screen.getByRole("button", {
      name: "Toggle password visibility",
    }),
  );

  expect(password).toHaveAttribute("type", "text");
});

it("logs in and navigates to workspaces", async () => {
  render(<AuthForm mode="login" />);

  const user = await fillCredentials();

  await user.click(
    screen.getByRole("button", {
      name: "Sign in",
    }),
  );

  await waitFor(() => {
    expect(mocks.login).toHaveBeenCalledWith(
      "test@example.com",
      "test-password",
    );

    expect(mocks.replace).toHaveBeenCalledWith(
      "/workspaces",
    );

    expect(mocks.refresh).toHaveBeenCalled();
  });

  expect(mocks.register).not.toHaveBeenCalled();
});

it("registers and then logs in", async () => {
  render(<AuthForm mode="register" />);

  const user = await fillCredentials();

  await user.click(
    screen.getByRole("button", {
      name: "Create account",
    }),
  );

  await waitFor(() => {
    expect(mocks.register).toHaveBeenCalledOnce();
    expect(mocks.login).toHaveBeenCalledOnce();
  });

  expect(
    mocks.register.mock.invocationCallOrder[0],
  ).toBeLessThan(
    mocks.login.mock.invocationCallOrder[0],
  );
});

it("displays authentication errors", async () => {
  mocks.login.mockRejectedValue(
    new Error("Invalid credentials"),
  );

  render(<AuthForm mode="login" />);

  const user = await fillCredentials();

  await user.click(
    screen.getByRole("button", {
      name: "Sign in",
    }),
  );

  expect(
    await screen.findByRole("alert"),
  ).toHaveTextContent("Invalid credentials");

  expect(mocks.replace).not.toHaveBeenCalled();
});

it("does not log in after registration fails", async () => {
  mocks.register.mockRejectedValue(
    new Error("Account already exists"),
  );

  render(<AuthForm mode="register" />);

  const user = await fillCredentials();

  await user.click(
    screen.getByRole("button", {
      name: "Create account",
    }),
  );

  expect(
    await screen.findByRole("alert"),
  ).toHaveTextContent("Account already exists");

  expect(mocks.login).not.toHaveBeenCalled();
});