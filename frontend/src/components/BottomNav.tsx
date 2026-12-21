import type { ReactNode } from "react";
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
  const items: Array<{ key: Tab; label: string; icon: ReactNode }> = [
    {
      key: "home",
      label: t(lang, "homeTab"),
      icon: (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="h-5 w-5">
          <path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1V10Z" />
        </svg>
      ),
    },
    {
      key: "orders",
      label: t(lang, "ordersTab"),
      icon: (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="h-5 w-5">
          <circle cx="12" cy="12" r="9" />
          <path d="M12 7v5l3 2" strokeLinecap="round" />
        </svg>
      ),
    },
    {
      key: "profile",
      label: t(lang, "profileTab"),
      icon: (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="h-5 w-5">
          <circle cx="12" cy="8" r="4" />
          <path d="M4 21c0-4 3.6-7 8-7s8 3 8 7" strokeLinecap="round" />
        </svg>
      ),
    },
  ];

  return (
    <div
      className="pointer-events-none fixed left-0 right-0 z-30 flex justify-center"
      style={{ bottom: mainButtonVisible ? "58px" : "calc(env(safe-area-inset-bottom, 0px) + 12px)" }}
    >
      <nav className="pointer-events-auto flex gap-1 rounded-full bg-tg-secondary p-1.5 shadow-xl">
        {items.map((item) => {
          const selected = item.key === value;
          return (
            <button
              key={item.key}
              type="button"
              onClick={() => onChange(item.key)}
              className={`relative flex w-20 flex-col items-center gap-0.5 rounded-full py-2 text-[10px] font-semibold transition ${
                selected ? "bg-tg-accent text-white" : "text-tg-hint"
              }`}
            >
              {item.icon}
              <span>{item.label}</span>
              {item.key === "orders" && activeCount > 0 && !selected && (
                <span className="absolute right-3 top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-tg-accent px-1 text-[9px] font-bold text-white">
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
