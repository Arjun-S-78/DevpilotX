import { useState, type FormEvent } from "react";
import { GitBranch, Route, ShieldCheck } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { BrandLogo } from "../components/BrandLogo";
import { useAuth } from "../context/AuthContext";

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email, password);
      navigate("/");
    } catch (err: unknown) {
      const detail =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ??
        "Unable to sign in. Please verify your credentials.";
      setError(detail);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-[#09090b] text-zinc-900 dark:text-zinc-100 grid lg:grid-cols-2">
      <div className="hidden lg:flex flex-col justify-between p-12 border-r border-zinc-200 dark:border-zinc-800/80 bg-white dark:bg-[#0c0c0f] dp-grid-bg">
        <BrandLogo size="lg" subtitle="Software Engineering Intelligence" />

        <div className="max-w-md space-y-6">
          <h2 className="text-3xl font-semibold tracking-tight leading-tight">
            Know what your code change will break, before it ships.
          </h2>
          <p className="text-sm text-zinc-600 dark:text-zinc-400 leading-relaxed">
            DevPilot X maps functions, APIs, database interactions, and critical business journeys using verifiable
            static analysis—never guesswork.
          </p>

          <div className="space-y-3 pt-2 text-xs">
            <div className="flex items-center gap-3 p-3 rounded-lg border border-zinc-200 dark:border-zinc-800 bg-zinc-50/80 dark:bg-zinc-900/70">
              <GitBranch className="h-4 w-4 text-cyan-500 shrink-0" />
              <span>Line-level AST &amp; NetworkX dependency graph across services</span>
            </div>
            <div className="flex items-center gap-3 p-3 rounded-lg border border-zinc-200 dark:border-zinc-800 bg-zinc-50/80 dark:bg-zinc-900/70">
              <Route className="h-4 w-4 text-emerald-500 shrink-0" />
              <span>ImpactTwin business journey digital twin with MAPPED / BROKEN telemetry</span>
            </div>
            <div className="flex items-center gap-3 p-3 rounded-lg border border-zinc-200 dark:border-zinc-800 bg-zinc-50/80 dark:bg-zinc-900/70">
              <ShieldCheck className="h-4 w-4 text-amber-500 shrink-0" />
              <span>Explainable 0–100 risk scoring &amp; OpenAPI breaking-change detection</span>
            </div>
          </div>
        </div>

        <div className="text-xs text-zinc-500 dark:text-zinc-500 font-mono">
          DP · Evidence-First Change Intelligence Platform
        </div>
      </div>

      <div className="flex items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-md space-y-6">
          <div className="lg:hidden">
            <BrandLogo size="md" />
          </div>

          <div className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-[#111114] p-7 shadow-xs">
            <div className="mb-6">
              <h1 className="text-xl font-semibold tracking-tight">Sign in to DevPilot X</h1>
              <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-1">
                Enter your workspace credentials to continue.
              </p>
            </div>

            {error && (
              <div className="mb-4 rounded-lg border border-rose-300 dark:border-rose-500/40 bg-rose-50 dark:bg-rose-500/10 px-3 py-2 text-xs text-rose-700 dark:text-rose-300">
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label htmlFor="login-email" className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                  Email address
                </label>
                <input
                  id="login-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="developer@company.com"
                  className="w-full rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-cyan-500"
                />
              </div>

              <div>
                <label
                  htmlFor="login-password"
                  className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1.5"
                >
                  Password
                </label>
                <input
                  id="login-password"
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-cyan-500"
                />
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="w-full rounded-lg bg-zinc-900 hover:bg-zinc-800 dark:bg-cyan-600 dark:hover:bg-cyan-500 disabled:opacity-50 text-white font-medium py-2.5 text-sm transition-colors"
              >
                {submitting ? "Signing in..." : "Sign in"}
              </button>
            </form>

            <p className="mt-6 text-center text-xs text-zinc-500 dark:text-zinc-400">
              New to DevPilot X?{" "}
              <Link to="/register" className="text-cyan-600 dark:text-cyan-400 font-medium hover:underline">
                Create an account
              </Link>
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
