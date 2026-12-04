import { BookOpenText } from "lucide-react";
import Link from "next/link";

export default function Brand() {
  return (
    <Link
      href="/"
      className="inline-flex items-center gap-2.5"
    >
      <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-accent text-white">
        <BookOpenText size={20} />
      </span>

      <span className="text-xl font-semibold tracking-tight">
        RagCite
      </span>
    </Link>
  );
}