interface BrandLogoProps {
  size?: "sm" | "md" | "lg";
  showText?: boolean;
  subtitle?: string;
}

export function BrandLogo({
  size = "md",
  showText = true,
  subtitle = "Change Intelligence",
}: BrandLogoProps) {
  const boxSize = size === "sm" ? "h-8 w-8" : size === "lg" ? "h-11 w-11" : "h-9 w-9";

  return (
    <div className="flex items-center gap-3 select-none">
      <div
        className={`${boxSize} shrink-0 rounded-xl bg-zinc-950 dark:bg-zinc-900 border border-zinc-800 dark:border-zinc-700/80 shadow-xs flex items-center justify-center`}
      >
        <svg viewBox="0 0 64 64" fill="none" className="w-[72%] h-[72%]" aria-label="DP Logo">
          <path
            d="M11 18H23.5C30.8 18 35.5 23 35.5 32C35.5 41 30.8 46 23.5 46H11V18Z"
            stroke="#F4F4F5"
            strokeWidth="4.6"
            strokeLinejoin="round"
          />
          <path
            d="M38.5 46V18H48.5C53 18 55.8 21 55.8 25.6C55.8 30.2 53 33.2 48.5 33.2H38.5"
            stroke="#06B6D4"
            strokeWidth="4.6"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <circle cx="52" cy="44" r="4" fill="#10B981" />
        </svg>
      </div>
      {showText && (
        <div className="leading-tight">
          <div className="font-semibold tracking-tight text-sm text-zinc-900 dark:text-zinc-100 flex items-center gap-1.5">
            <span>DevPilot</span>
            <span className="text-[11px] font-mono px-1.5 py-0.5 rounded bg-cyan-500/10 text-cyan-700 dark:text-cyan-300 border border-cyan-500/20">
              X
            </span>
          </div>
          {subtitle && (
            <div className="text-[11px] text-zinc-500 dark:text-zinc-400 tracking-wide mt-0.5">{subtitle}</div>
          )}
        </div>
      )}
    </div>
  );
}
