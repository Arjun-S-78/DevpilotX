import { Layers } from "lucide-react";

interface ModulePlaceholderPageProps {
  title: string;
  phase: string;
  description: string;
}

export function ModulePlaceholderPage({ title, phase, description }: ModulePlaceholderPageProps) {
  return (
    <div className="space-y-6">
      <div>
        <div className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-indigo-100 text-indigo-700 dark:bg-indigo-500/15 dark:text-indigo-300 mb-2">
          {phase}
        </div>
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
      </div>

      <div className="rounded-xl border border-dashed border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 p-12 text-center">
        <Layers className="h-10 w-10 text-slate-400 mx-auto mb-3" />
        <h2 className="text-base font-semibold">Ready for {phase} Implementation</h2>
        <p className="text-sm text-slate-500 dark:text-slate-400 mt-1 max-w-lg mx-auto">{description}</p>
      </div>
    </div>
  );
}
