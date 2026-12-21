import { t, type Lang } from "../i18n";
import type { Tab } from "../types";

interface BottomNavProps {
  value: Tab;
  onChange: (tab: Tab) => void;
  activeCount: number;
  mainButtonVisible: boolean;
  lang: Lang;
}

export default function BottomNav({
  value,
  onChange,
  activeCount,
  mainButtonVisible,
  lang,
}: BottomNavProps) {
  const items: Array<{ key: Tab; label: string; icon: React.ReactNode }> = [
    {
      key: "home",
      label: t(lang, "homeTab"),
      icon: (
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinejoin="round"
          className="h-[22px] w-[22px]"
          aria-hidden="true"
        >
          <path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1V10Z" />
        </svg>
      ),
    },
    {
      key: "orders",
      label: t(lang, "ordersTab"),
      icon: (
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinecap="round"
          className="h-[22px] w-[22px]"
          aria-hidden="true"
        >
          <circle cx="12" cy="12" r="9" />
          <path d="M12 7v5l3 2" />
        </svg>
      ),
    },
    {
      key: "profile",
      label: t(lang, "profileTab"),
      icon: (
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinecap="round"
          className="h-[22px] w-[22px]"
          aria-hidden="true"
        >
          <circle cx="12" cy="8" r="4" />
          <path d="M4 21c0-4 3.6-7 8-7s8 3 8 7" />
        </svg>
      ),
    },
  ];

  return (
    <div
      className="pointer-events-none fixed inset-x-0 z-30 flex justify-center"
      style={{
        bottom: mainButtonVisible
          ? "58px"
          : "calc(env(safe-area-inset-bottom, 0px) + 12px)",
      }}
    >
      <nav
        aria-label={t(lang, "appName")}
        className="pointer-events-auto flex items-center gap-1 rounded-full border border-white/5 bg-[#161618]/80 px-2 py-1.5 shadow-2xl backdrop-blur-xl"
      >
        {items.map((item) => {
          const active = item.key === value;
          return (
            <button
              key={item.key}
              type="button"
              onClick={() => onChange(item.key)}
              aria-label={item.label}
              aria-current={active ? "page" : undefined}
              className={`relative flex h-11 w-14 items-center justify-center rounded-full transition ${
                active ? "text-white" : "text-white/40 hover:text-white/70"
              }`}
            >
              {item.icon}

              {active && (
                <span className="absolute bottom-1 left-1/2 h-[3px] w-5 -translate-x-1/2 rounded-full bg-white" />
              )}

              {item.key === "orders" && activeCount > 0 && !active && (
                <span className="absolute right-1.5 top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-cyan-400 px-1 text-[9px] font-bold text-[#04211D]">
                  {activeCount}
                </span>
              )}
            </button>
          );
        })}
      </nav>
    </div>
  );
}
