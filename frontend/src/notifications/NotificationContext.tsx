import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";
import { ApiError } from "../api/http";

export type ToastKind = "success" | "error" | "email" | "info";

export interface Toast {
  id: number;
  kind: ToastKind;
  title: string;
  body?: string;
}

export interface SimulatedEmail {
  id: number;
  to: string;
  subject: string;
  body: string;
  sentAt: string;
}

interface NotificationApi {
  toasts: Toast[];
  outbox: SimulatedEmail[];
  notify: (kind: ToastKind, title: string, body?: string) => void;
  notifyError: (error: unknown, title?: string) => void;
  sendSimulatedEmail: (email: { to: string; subject: string; body: string }) => void;
  dismissToast: (toastId: number) => void;
  clearOutbox: () => void;
}

const NotificationContext = createContext<NotificationApi | null>(null);

const TOAST_LIFETIME_MS = 6000;
let nextNotificationId = 1;

export function describeError(error: unknown): string {
  if (error instanceof ApiError) {
    const status = error.status === 0 ? "network" : `HTTP ${error.status}`;
    return `${status} ${error.code}: ${error.message}`;
  }
  return error instanceof Error ? error.message : String(error);
}

export function NotificationProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const [outbox, setOutbox] = useState<SimulatedEmail[]>([]);

  const dismissToast = useCallback((toastId: number) => {
    setToasts((current) => current.filter((toast) => toast.id !== toastId));
  }, []);

  const notify = useCallback(
    (kind: ToastKind, title: string, body?: string) => {
      const toast: Toast = { id: nextNotificationId++, kind, title, body };
      setToasts((current) => [...current, toast]);
      window.setTimeout(() => dismissToast(toast.id), TOAST_LIFETIME_MS);
    },
    [dismissToast],
  );

  const notifyError = useCallback(
    (error: unknown, title = "Request failed") => {
      notify("error", title, describeError(error));
    },
    [notify],
  );

  const sendSimulatedEmail = useCallback(
    (email: { to: string; subject: string; body: string }) => {
      const sent: SimulatedEmail = { ...email, id: nextNotificationId++, sentAt: new Date().toISOString() };
      console.groupCollapsed(`%c[email] to ${sent.to}: ${sent.subject}`, "color:#7c3aed;font-weight:bold");
      console.log(`To: ${sent.to}\nSubject: ${sent.subject}\nSent: ${sent.sentAt}\n\n${sent.body}`);
      console.groupEnd();
      setOutbox((current) => [sent, ...current]);
      notify("email", `Email sent to ${sent.to}`, sent.subject);
    },
    [notify],
  );

  const clearOutbox = useCallback(() => setOutbox([]), []);

  const value = useMemo(
    () => ({ toasts, outbox, notify, notifyError, sendSimulatedEmail, dismissToast, clearOutbox }),
    [toasts, outbox, notify, notifyError, sendSimulatedEmail, dismissToast, clearOutbox],
  );

  return <NotificationContext.Provider value={value}>{children}</NotificationContext.Provider>;
}

export function useNotifications(): NotificationApi {
  const context = useContext(NotificationContext);
  if (!context) throw new Error("useNotifications must be used inside NotificationProvider");
  return context;
}

export function ToastStack() {
  const { toasts, dismissToast } = useNotifications();
  return (
    <div className="toast-stack" role="status" aria-live="polite">
      {toasts.map((toast) => (
        <div key={toast.id} className={`toast toast-${toast.kind}`} onClick={() => dismissToast(toast.id)}>
          <strong>
            {toast.kind === "email" ? "✉ " : ""}
            {toast.title}
          </strong>
          {toast.body && <div className="toast-body">{toast.body}</div>}
        </div>
      ))}
    </div>
  );
}
