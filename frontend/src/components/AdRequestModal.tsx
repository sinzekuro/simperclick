import { useEffect, useState } from "react";
import { t, type Lang } from "../i18n";
import ModalSheet from "./ModalSheet";

interface AdRequestModalProps {
  open: boolean;
  lang: Lang;
  initialContact: string;
  busy: boolean;
  onClose: () => void;
  onSubmit: (contact: string, message: string) => void;
}

export default function AdRequestModal({
  open,
  lang,
  initialContact,
  busy,
  onClose,
  onSubmit,
}: AdRequestModalProps) {
  const [contact, setContact] = useState(initialContact);
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (open) setContact(initialContact);
  }, [open, initialContact]);

  if (!open) return null;

  return (
    <ModalSheet title={t(lang, "adTitle")} onClose={onClose}>
        <p className="mt-1 text-xs text-tg-hint">{t(lang, "adHint")}</p>

        <label className="mt-5 block text-xs font-semibold text-tg-hint">
          {t(lang, "adContact")}
          <input
            value={contact}
            maxLength={255}
            disabled={busy}
            onChange={(event) => setContact(event.target.value)}
            placeholder={t(lang, "adContactPlaceholder")}
            className="mt-2 w-full rounded-xl bg-tg-secondary px-3 py-3 text-sm text-tg-text outline-none placeholder:text-tg-hint"
          />
        </label>

        <label className="mt-4 block text-xs font-semibold text-tg-hint">
          {t(lang, "adMessage")}
          <textarea
            value={message}
            maxLength={2000}
            disabled={busy}
            onChange={(event) => setMessage(event.target.value)}
            placeholder={t(lang, "adMessagePlaceholder")}
            rows={4}
            className="mt-2 w-full resize-none rounded-xl bg-tg-secondary px-3 py-3 text-sm text-tg-text outline-none placeholder:text-tg-hint"
          />
        </label>
        <p className="mt-1 text-right text-[10px] text-tg-hint">{message.length}/2000</p>

        <button
          type="button"
          disabled={busy || contact.trim().length < 2 || message.trim().length < 3}
          onClick={() => onSubmit(contact.trim(), message.trim())}
          className="mt-3 w-full rounded-xl bg-gradient-to-r from-[#22D3EE] to-[#14B8A6] py-3.5 text-sm font-bold text-[#03211d] shadow-[0_10px_30px_rgba(34,211,238,0.16)] disabled:opacity-50 active:scale-[0.99]"
        >
          {busy ? t(lang, "adSending") : t(lang, "adSend")}
        </button>
        <button
          type="button"
          onClick={onClose}
          className="mt-3 w-full rounded-xl bg-tg-secondary py-3 text-sm font-semibold text-tg-text"
        >
          {t(lang, "close")}
        </button>
    </ModalSheet>
  );
}
