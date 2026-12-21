import type { Lang } from "../i18n";

const TITLES: Record<Lang, { top: string; bottom: string }> = {
  RU: { top: "Прием SMS на", bottom: "временные номера" },
  EN: { top: "Receive SMS on", bottom: "temporary numbers" },
};

export default function PromoBanner({ lang }: { lang: Lang }) {
  const text = TITLES[lang];

  return (
    <div className="relative flex h-[130px] items-center overflow-hidden rounded-2xl border border-cyan-500/20 bg-gradient-to-r from-[#09090B] via-[#0B1E24] to-[#0E2930]">
      <div className="relative h-full w-36 shrink-0">
        <img
          src="/promo-sim.png"
          alt="SIM"
          onError={(event) => {
            event.currentTarget.style.display = "none";
          }}
          className="h-full w-36 object-cover"
        />
        <div className="pointer-events-none absolute inset-y-0 right-0 w-16 bg-gradient-to-r from-transparent via-[#0B1E24]/70 to-[#0B1E24]" />
      </div>

      <div className="min-w-0 flex-1 pr-4">
        <p className="text-lg font-bold leading-tight text-white">{text.top}</p>
        <p className="text-lg font-bold italic leading-tight text-cyan-400">{text.bottom}</p>
      </div>
    </div>
  );
}
