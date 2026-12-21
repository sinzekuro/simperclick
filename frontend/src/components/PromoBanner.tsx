import type { Lang } from "../i18n";

const TITLES: Record<Lang, { top: string; bottom: string }> = {
  RU: { top: "Прием SMS на", bottom: "временные номера" },
  EN: { top: "Receive SMS on", bottom: "temporary numbers" },
};

function SimIcon() {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinejoin="round"
      className="h-7 w-7 text-[#22D3EE]"
      aria-hidden="true"
    >
      <path d="M7 3h7l5 5v12a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1Z" />
      <rect x="9" y="11" width="6" height="6" rx="1.2" />
    </svg>
  );
}

export default function PromoBanner({ lang }: { lang: Lang }) {
  const text = TITLES[lang];

  return (
    <div className="relative h-36 overflow-hidden rounded-2xl border border-cyan-500/20 bg-gradient-to-r from-[#09090B] via-[#0B191E] to-[#06B6D4]/20">
      <img
        src="/promo-sim.png"
        alt=""
        onError={(event) => {
          event.currentTarget.style.display = "none";
        }}
        className="absolute inset-0 h-full w-full object-cover"
      />
      <div className="pointer-events-none absolute inset-0 bg-gradient-to-r from-[#09090B]/85 via-[#09090B]/55 to-transparent" />

      <div className="relative flex h-full items-center gap-4 px-4">
        <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-xl border border-cyan-400/20 bg-[#161618]/80">
          <SimIcon />
        </div>
        <div className="min-w-0">
          <p className="text-lg font-bold leading-snug text-white">{text.top}</p>
          <p className="text-lg font-bold italic leading-snug text-[#22D3EE]">
            {text.bottom}
          </p>
        </div>
      </div>
    </div>
  );
}
