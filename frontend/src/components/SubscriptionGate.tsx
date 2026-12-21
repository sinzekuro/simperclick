import { t, type Lang } from "../i18n";

interface SubscriptionGateProps {
  channelUrl: string;
  lang: Lang;
  onOpen: () => void;
  onCheck: () => void;
  busy: boolean;
}

export default function SubscriptionGate({
  channelUrl,
  lang,
  onOpen,
  onCheck,
  busy,
}: SubscriptionGateProps) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-tg-bg px-6">
      <div className="w-full max-w-sm rounded-3xl border border-tg-border bg-tg-secondary p-6 text-center">
        <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-2xl bg-tg-accent text-3xl text-white shadow-lg">
          ✈
        </div>
        <h1 className="mt-5 text-xl font-extrabold text-tg-text">{t(lang, "appName")}</h1>
        <h2 className="mt-3 text-lg font-bold text-tg-text">{t(lang, "subscriptionTitle")}</h2>
        <p className="mt-2 text-sm leading-relaxed text-tg-hint">{t(lang, "subscriptionText")}</p>

        <button
          type="button"
          onClick={onOpen}
          className="mt-6 w-full rounded-xl bg-tg-accent py-3.5 text-sm font-bold text-white active:scale-[0.99]"
        >
          {t(lang, "subscribeButton")}
        </button>
        <button
          type="button"
          disabled={busy}
          onClick={onCheck}
          className="mt-3 w-full rounded-xl border border-tg-accent py-3.5 text-sm font-bold text-tg-accent disabled:opacity-50 active:scale-[0.99]"
        >
          {busy ? t(lang, "checking") : t(lang, "checkSubscription")}
        </button>
        <p className="mt-4 text-[11px] text-tg-hint">{channelUrl}</p>
      </div>
    </div>
  );
}
