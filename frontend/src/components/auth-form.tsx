"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import {
  Eye,
  EyeOff,
  LoaderCircle,
  ArrowRight,
} from "lucide-react";

import { api } from "@/lib/api";
import { errorMessage } from "@/lib/utils";

export default function AuthForm({
  mode,
}: {
  mode: "login" | "register";
}) {
  const router = useRouter();

  const isRegister = mode === "register";

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [visible, setVisible] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent) {
    event.preventDefault();

    setLoading(true);
    setError("");

    try {
      if (isRegister) {
        await api.register(
          email.trim(),
          password,
        );
      }

      await api.login(
        email.trim(),
        password,
      );

      router.replace("/workspaces");
      router.refresh();
    } catch (error) {
      setError(errorMessage(error));
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      <h1 className="text-3xl font-semibold tracking-tight">
        {isRegister
          ? "Create your account"
          : "Welcome back"}
      </h1>

      <p className="mt-2 text-sm text-muted">
        {isRegister
          ? "Start building your knowledge base."
          : "Sign in to your RagCite workspace."}
      </p>

      <form
        onSubmit={submit}
        className="mt-8 space-y-5"
      >
        {error && (
          <div role="alert" className="error-box">
            {error}
          </div>
        )}

        <div>
          <label
            htmlFor="email"
            className="mb-2 block text-sm font-medium"
          >
            Email address
          </label>

          <input
            id="email"
            className="input"
            type="email"
            placeholder="you@example.com"
            value={email}
            maxLength={255}
            required
            autoComplete="email"
            onChange={(event) =>
              setEmail(event.target.value)
            }
          />
        </div>

        <div>
          <label
            htmlFor="password"
            className="mb-2 block text-sm font-medium"
          >
            Password
          </label>

          <div className="relative">
            <input
              id="password"
              className="input pr-12"
              type={visible ? "text" : "password"}
              value={password}
              minLength={isRegister ? 8 : 1}
              maxLength={128}
              required
              autoComplete={
                isRegister
                  ? "new-password"
                  : "current-password"
              }
              placeholder="Enter your password"
              onChange={(event) =>
                setPassword(event.target.value)
              }
            />

            <button
              type="button"
              aria-label="Toggle password visibility"
              className="icon-button absolute right-1 top-1"
              onClick={() => setVisible(!visible)}
            >
              {visible
                ? <EyeOff size={18} />
                : <Eye size={18} />}
            </button>
          </div>

          {isRegister && (
            <p className="mt-2 text-xs text-muted">
              Minimum 8 characters.
            </p>
          )}
        </div>

        <button
          disabled={loading}
          className="btn-primary w-full"
        >
          {loading ? (
            <LoaderCircle
              size={18}
              className="animate-spin"
            />
          ) : (
            <>
              {isRegister
                ? "Create account"
                : "Sign in"}
              <ArrowRight size={16} />
            </>
          )}
        </button>
      </form>

      <p className="mt-6 text-center text-sm text-muted">
        {isRegister
          ? "Already have an account?"
          : "New to RagCite?"}{" "}

        <Link
          className="font-medium text-accent"
          href={isRegister ? "/login" : "/register"}
        >
          {isRegister ? "Sign in" : "Create account"}
        </Link>
      </p>
    </>
  );
}