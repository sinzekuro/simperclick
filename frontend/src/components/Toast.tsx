interface ToastProps {
  message: string;
  error: boolean;
}

export default function Toast({ message, error }: ToastProps) {
  if (!message) return null;

  return (
    <div
      role={error ? "alert" : "status"}
      aria-atomic="true"
      className={`toast-in fixed bottom-24 left-1/2 z-50 max-w-[90vw] -translate-x-1/2 rounded-xl px-4 py-3 text-center text-sm font-medium shadow-lg ${
        error ? "bg-tg-danger text-white" : "bg-tg-text text-tg-bg"
      }`}
    >
      {message}
    </div>
  );
}
