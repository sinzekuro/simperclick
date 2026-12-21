import { useEffect, useState } from "react";
import { t, type Lang } from "../i18n";

function SimCard() {
  return (
    <svg viewBox="0 0 120 120" className="h-24 w-24 shrink-0 drop-shadow-xl">
      <defs>
        <linearGradient id="simBody" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#3a3a3a" />
          <stop offset="100%" stopColor="#111111" />
        </linearGradient>
        <linearGradient id="simEdge" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#ff9a3d" />
          <stop offset="100%" stopColor="#ff6b00" />
        </linearGradient>
      </defs>
      <path
        d="M24 12h48l24 24v72a4 4 0 0 1-4 4H24a4 4 0 0 1-4-4V16a4 4 0 0 1 4-4Z"
        fill="url(#simBody)"
        stroke="url(#simEdge)"
        strokeWidth="2.5"
      />
      <path d="M72 12v24h24" fill="none" stroke="url(#simEdge)" strokeWidth="2.5" />
      <rect x="34" y="48" width="34" height="26" rx="4" fill="#1d1d1d" stroke="#ff6b00" strokeWidth="1.5" />
      <rect x="74" y="48" width="14" height="26" rx="3" fill="#1d1d1d" stroke="#ff6b00" strokeWidth="1.5" />
      <path d="M38 86h44M38 96h30" stroke="#ff6b00" strokeWidth="3" strokeLinecap="round" opacity="0.8" />
      <text x="34" y="42" fill="#ff6b00" fontSize="9" fontWeight="700" letterSpacing="1">
        SPC
      </text>
    </svg>
  );
}

export default function PromoBanner({ lang }: { lang: Lang }) {
  const [slide, setSlide] = useState(0);

  useEffect(() => {
    const timer = window.setInterval(() => setSlide((value) => (value + 1) % 2), 4000);
    return () => clearInterval(timer);
  }, []);

  const text = slide === 0 ? t(lang, "promo1") : t(lang, "promo2");

  return (
    <div className="overflow-hidden rounded-2xl border border-white/5">
      <div
        className="flex h-36 items-center gap-3 px-4"
        style={{
          background:
            "radial-gradient(circle at 85% 15%, rgba(255,107,0,0.38), transparent 45%), linear-gradient(120deg, #232323 0%, #0c0c0c 100%)",
        }}
      >
        <SimCard />
        <div className="min-w-0">
          <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-orange-400">
            SPC | SimPerClick
          </p>
          <p className="mt-2 text-xl font-extrabold leading-tight text-white">{text}</p>
        </div>
      </div>
      <div className="flex justify-center gap-1.5 bg-black py-2">
        {[0, 1].map((index) => (
          <button
            key={index}
            type="button"
            aria-label={`slide ${index + 1}`}
            onClick={() => setSlide(index)}
            className={`h-1.5 rounded-full transition-all ${
              slide === index ? "w-4 bg-white" : "w-1.5 bg-white/40"
            }`}
          />
        ))}
      </div>
    </div>
  );
}
