import Link from "next/link";
import { ArrowLeft, PackageSearch } from "lucide-react";
import { Button } from "@/components/ui/button";

export default function NotFound() {
  return (
    <div className="mx-auto flex min-h-[70vh] max-w-2xl flex-col items-center justify-center px-4 text-center">
      <div className="mb-5 flex h-16 w-16 items-center justify-center rounded-2xl bg-violet-500/15 border border-violet-500/30">
        <PackageSearch className="h-8 w-8 text-violet-400" />
      </div>
      <p className="font-mono text-sm text-cyan-400">404 · OUT OF STOCK</p>
      <h1 className="mt-2 text-3xl sm:text-4xl font-bold tracking-tight">
        Looks like this shelf is empty.
      </h1>
      <p className="mt-3 text-sm text-muted-foreground max-w-md">
        We couldn&apos;t find that page. Head back to the QuickStock AI dashboard or check our
        real Gut vs AI backtest.
      </p>
      <div className="mt-6 flex flex-wrap justify-center gap-3">
        <Link href="/">
          <Button variant="secondary">
            <ArrowLeft className="h-4 w-4" /> Back Home
          </Button>
        </Link>
        <Link href="/dashboard">
          <Button>Open Live Dashboard</Button>
        </Link>
      </div>
    </div>
  );
}
