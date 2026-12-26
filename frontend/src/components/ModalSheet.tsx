import { useEffect, useId, useRef, type ReactNode } from "react";

interface ModalSheetProps {
  title: string;
  onClose: () => void;
  children: ReactNode;
  className?: string;
}

export default function ModalSheet({ title, onClose, children, className = "" }: ModalSheetProps) {
  const titleId = useId();
  const panel = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const previous = document.activeElement;
    const overflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    panel.current?.focus({ preventScroll: true });
    return () => {
      document.body.style.overflow = overflow;
      if (previous instanceof HTMLElement) previous.focus({ preventScroll: true });
    };
  }, []);

  return (
    <div
      className="fade-in fixed inset-0 z-40 flex items-end justify-center bg-black/60"
      onClick={(event) => { if (event.target === event.currentTarget) onClose(); }}
    >
      <div
        ref={panel}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        onKeyDown={(event) => {
          if (event.key === "Escape") onClose();
          if (event.key !== "Tab") return;
          const controls = event.currentTarget.querySelectorAll<HTMLElement>("button:enabled, input:enabled, textarea:enabled, a[href]");
          const first = controls[0];
          const last = controls[controls.length - 1];
          if (event.shiftKey && (event.target === first || event.target === event.currentTarget)) {
            event.preventDefault();
            last?.focus();
          } else if (!event.shiftKey && event.target === last) {
            event.preventDefault();
            first?.focus();
          }
        }}
        className={`max-h-full w-full max-w-md overflow-y-auto overscroll-contain rounded-t-3xl bg-tg-bg p-5 outline-none ${className}`}
        style={{ paddingBottom: "calc(env(safe-area-inset-bottom, 0px) + 24px)" }}
      >
        <div className="mx-auto mb-4 h-1 w-10 rounded-full bg-tg-hint opacity-40" />
        <h2 id={titleId} className="text-lg font-extrabold text-tg-text">{title}</h2>
        {children}
      </div>
    </div>
  );
}
