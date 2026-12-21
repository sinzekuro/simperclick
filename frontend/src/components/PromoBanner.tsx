import type { Lang } from "../i18n";

const CAPTIONS: Record<Lang, string> = {
  RU: "Виртуальные номера для приёма SMS",
  EN: "Virtual numbers for receiving SMS",
};

export default function PromoBanner({ lang }: { lang: Lang }) {
  return (
    <div className="flex h-[130px] flex-col items-center justify-center gap-2 rounded-2xl border border-cyan-500/20 bg-gradient-to-r from-[#09090B] via-[#0B1E24] to-[#0E2930] px-4">
      <img
        src="/logo-text.png"
        alt="SPC | SimPerClick"
        className="h-11 w-auto object-contain drop-shadow-[0_0_15px_rgba(34,211,238,0.35)]"
      />
      <p className="text-xs text-cyan-200/70">{CAPTIONS[lang]}</p>
    </div>
  );
}
