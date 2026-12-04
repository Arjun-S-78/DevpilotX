import { useState, type FormEvent } from "react";
import { Lock, Route, ShieldAlert } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { BrandLogo } from "../components/BrandLogo";
import { useAuth } from "../context/AuthContext";

export function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [fullName, setFullName] = useState("");
  const [organizationName, setOrganizationName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await register({
        email,
        full_name: fullName,
        password,
        organization_name: organizationName.trim() || undefined,
      });
      navigate("/");
    } catch (err: unknown) {
      const detail =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ??
        "Registration failed. Please check your inputs.";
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
            Initialize your isolated engineering intelligence workspace.
          </h2>
          <p className="text-sm text-zinc-600 dark:text-zinc-400 leading-relaxed">
            Connect repositories in read-only mode, build live architecture dependency graphs, and verify customer
            checkout or critical workflows before every release.
          </p>

          <div className="space-y-3 pt-2 text-xs">
            <div className="flex items-center gap-3 p-3 rounded-lg border border-zinc-200 dark:border-zinc-800 bg-zinc-50/80 dark:bg-zinc-900/70">
              <Lock className="h-4 w-4 text-emerald-500 shrink-0" />
              <span>Read-only repository ingestion with automatic secret redaction</span>
            </div>
            <div className="flex items-center gap-3 p-3 rounded-lg border border-zinc-200 dark:border-zinc-800 bg-zinc-50/80 dark:bg-zinc-900/70">
              <Route className="h-4 w-4 text-cyan-500 shrink-0" />
              <span>Human-approved ImpactTwin business journey mapping</span>
            </div>
            <div className="flex items-center gap-3 p-3 rounded-lg border border-zinc-200 dark:border-zinc-800 bg-zinc-50/80 dark:bg-zinc-900/70">
              <ShieldAlert className="h-4 w-4 text-amber-500 shrink-0" />
              <span>Sandboxed failure drills and downloadable audit-ready reports</span>
            </div>
          </div>
        </div>

        <div className="text-xs text-zinc-500 font-mono">DP · Deterministic Analysis First</div>
      </div>

      <div className="flex items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-md space-y-6">
          <div className="lg:hidden">
            <BrandLogo size="md" />
          </div>

          <div className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-[#111114] p-7 shadow-xs">
            <div className="mb-6">
              <h1 className="text-xl font-semibold tracking-tight">Create your workspace</h1>
              <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-1">
                Start analyzing code impact and business journeys.
              </p>
            </div>

            {error && (
              <div className="mb-4 rounded-lg border border-rose-300 dark:border-rose-500/40 bg-rose-50 dark:bg-rose-500/10 px-3 py-2 text-xs text-rose-700 dark:text-rose-300">
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label htmlFor="reg-name" className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                  Full name
                </label>
                <input
                  id="reg-name"
                  type="text"
                  required
                  minLength={2}
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Arjun Sharma"
                  className="w-full rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-cyan-500"
                />
              </div>

              <div>
                <label htmlFor="reg-org" className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                  Workspace / Organization name <span className="text-zinc-400">(optional)</span>
                </label>
                <input
                  id="reg-org"
                  type="text"
                  value={organizationName}
                  onChange={(e) => setOrganizationName(e.target.value)}
                  placeholder="Engineering Platform"
                  className="w-full rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-cyan-500"
                />
              </div>

              <div>
                <label htmlFor="reg-email" className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                  Email address
                </label>
                <input
                  id="reg-email"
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
                  htmlFor="reg-password"
                  className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1.5"
                >
                  Password <span className="text-zinc-400">(min 8 chars)</span>
                </label>
                <input
                  id="reg-password"
                  type="password"
                  required
                  minLength={8}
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
                {submitting ? "Creating account..." : "Create account"}
              </button>
            </form>

            <p className="mt-6 text-center text-xs text-zinc-500 dark:text-zinc-400">
              Already have an account?{" "}
              <Link to="/login" className="text-cyan-600 dark:text-cyan-400 font-medium hover:underline">
                Sign in
              </Link>
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
