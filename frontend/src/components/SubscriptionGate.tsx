import { t, type Lang } from "../i18n";

interface SubscriptionGateProps {
  channelUrl: string;
  lang: Lang;
  onOpen: () => void;
  onCheck: () => void;
  busy: boolean;
  error: boolean;
}

export default function SubscriptionGate({
  channelUrl,
  lang,
  onOpen,
  onCheck,
  busy,
  error,
}: SubscriptionGateProps) {
  return (
    <div className="fixed inset-0 z-50 flex overflow-y-auto bg-tg-bg px-6 py-4">
      <div className="m-auto w-full max-w-sm rounded-3xl border border-tg-border bg-tg-secondary p-6 text-center">
        <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-2xl border border-[#22D3EE]/25 bg-[#22D3EE]/12 text-3xl text-[#22D3EE] shadow-[0_0_30px_rgba(34,211,238,0.18)]">
          ✈
        </div>
        <h1 className="mt-5 text-xl font-extrabold text-tg-text">{t(lang, "appName")}</h1>
        <h2 className="mt-3 text-lg font-bold text-tg-text">{t(lang, "subscriptionTitle")}</h2>
        <p role="status" className="mt-2 text-sm leading-relaxed text-tg-hint">
          {t(lang, error ? "subscriptionError" : "subscriptionText")}
        </p>

        <button
          type="button"
          onClick={onOpen}
          className="mt-6 w-full rounded-xl bg-gradient-to-r from-[#22D3EE] to-[#14B8A6] py-3.5 text-sm font-bold text-[#03211d] shadow-[0_10px_30px_rgba(34,211,238,0.16)] active:scale-[0.99]"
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
