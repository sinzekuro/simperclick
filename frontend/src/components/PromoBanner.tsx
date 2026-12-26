import { useEffect, useRef, useState, type TouchEvent } from "react";
import { hapticImpact } from "../telegram";

const LN_URL = "https://t.me/LNReputation_bot";
const ANLOK_URL = "https://t.me/unlackapp";
const SWIPE_THRESHOLD = 30;

const SLIDES = [
  { src: "/promo-banner-main.png", alt: "SPC | SimPerClick", url: null },
  { src: "/promo-banner-ln.png", alt: "LN Community", url: LN_URL },
  { src: "/promo-banner-anlok.png", alt: "АНЛОК — VPN, Донат и Подписки", url: ANLOK_URL },
];

export default function PromoBanner({ onOpenProfile }: { onOpenProfile: () => void }) {
  const [slide, setSlide] = useState(0);
  const touchStartX = useRef<number | null>(null);

  useEffect(() => {
    const timer = window.setInterval(() => {
      setSlide((current) => (current + 1) % SLIDES.length);
    }, 5000);
    return () => window.clearInterval(timer);
  }, []);

  const haptic = () => hapticImpact(window.Telegram?.WebApp ?? null, "light");

  const goTo = (index: number) => {
    haptic();
    setSlide(index);
  };

  const next = () => setSlide((current) => (current + 1) % SLIDES.length);
  const previous = () =>
    setSlide((current) => (current - 1 + SLIDES.length) % SLIDES.length);

  const handleSlideClick = (index: number) => {
    // HapticFeedback.impactOccurred('light') via the hapticImpact wrapper.
    haptic();
    const url = SLIDES[index]?.url;
    if (!url) {
      if (index === 0) onOpenProfile();
      return;
    }
    if (window.Telegram?.WebApp?.openTelegramLink) {
      window.Telegram.WebApp.openTelegramLink(url);
    } else {
      window.open(url, "_blank", "noopener,noreferrer");
    }
  };

  const handleTouchStart = (event: TouchEvent) => {
    touchStartX.current = event.touches[0]?.clientX ?? null;
  };

  const handleTouchEnd = (event: TouchEvent) => {
    if (touchStartX.current === null) return;
    const endX = event.changedTouches[0]?.clientX ?? touchStartX.current;
    const delta = endX - touchStartX.current;
    touchStartX.current = null;
    if (Math.abs(delta) < SWIPE_THRESHOLD) return;
    if (delta < 0) next();
    else previous();
  };

  return (
    <div>
      <div
        className="h-36 overflow-hidden rounded-2xl border border-cyan-500/20 sm:h-40"
        onTouchStart={handleTouchStart}
        onTouchEnd={handleTouchEnd}
      >
        <div
          className="flex h-full w-full transition-transform duration-500 ease-out"
          style={{ transform: `translateX(-${slide * 100}%)` }}
        >
          {SLIDES.map((item, index) => (
            <button
              key={item.src}
              type="button"
              onClick={() => handleSlideClick(index)}
              aria-label={item.alt}
              className="h-full w-full shrink-0 cursor-pointer transition active:scale-[0.99]"
            >
              <picture>
                <source type="image/webp" srcSet={item.src.replace(/\.png$/, ".webp")} />
                <img src={item.src} alt={item.alt} className="h-full w-full object-cover" />
              </picture>
            </button>
          ))}
        </div>
      </div>

      {/* One indicator per slide (3): derived from SLIDES.length. */}
      <div className="mt-2 flex justify-center gap-1.5">
        {SLIDES.map((item, index) => (
          <button
            key={item.src}
            type="button"
            onClick={() => goTo(index)}
            aria-label={`slide ${index + 1}`}
            aria-current={index === slide ? "true" : undefined}
            className={`rounded-full transition-all ${
              index === slide ? "h-1.5 w-4 bg-cyan-400" : "h-1.5 w-1.5 bg-zinc-600"
            }`}
          />
        ))}
      </div>
    </div>
  );
}
