import {
  FileSearch,
  MessagesSquare,
  ShieldCheck,
} from "lucide-react";

import Brand from "@/components/brand";
import ThemeToggle from "@/components/theme-toggle";

export default function AuthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <main className="grid min-h-screen lg:grid-cols-2">
      <section className="hidden flex-col justify-between bg-slate-950 p-12 text-white lg:flex">
        <Brand />

        <div className="max-w-lg">
          <p className="mb-4 text-sm font-medium text-indigo-400">
            DOCUMENT INTELLIGENCE
          </p>

          <h1 className="text-5xl font-semibold leading-tight tracking-tight">
            Your knowledge.
            <br />
            Better answers.
          </h1>

          <p className="mt-5 text-lg text-slate-400">
            Transform your documents into an
            intelligent, searchable knowledge base.
          </p>

          <div className="mt-12 space-y-6">
            <div className="flex gap-4">
              <FileSearch className="text-indigo-400" />
              <div>
                <h3>Hybrid document retrieval</h3>
                <p className="text-sm text-slate-400">
                  Semantic and keyword search combined.
                </p>
              </div>
            </div>

            <div className="flex gap-4">
              <MessagesSquare className="text-indigo-400" />
              <div>
                <h3>Grounded AI conversations</h3>
                <p className="text-sm text-slate-400">
                  Real-time answers with source citations.
                </p>
              </div>
            </div>

            <div className="flex gap-4">
              <ShieldCheck className="text-indigo-400" />
              <div>
                <h3>Isolated workspaces</h3>
                <p className="text-sm text-slate-400">
                  Keep your document collections separate.
                </p>
              </div>
            </div>
          </div>
        </div>

        <p className="text-sm text-slate-500">
          RagCite · AI Knowledge Assistant
        </p>
      </section>

      <section className="relative flex min-h-screen items-center justify-center p-6">
        <div className="absolute right-6 top-6">
          <ThemeToggle />
        </div>

        <div className="w-full max-w-md">
          <div className="mb-10 lg:hidden">
            <Brand />
          </div>

          {children}
        </div>
      </section>
    </main>
  );
}