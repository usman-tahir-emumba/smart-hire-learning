import type { ReactNode } from "react";
import { FieldMessages } from "./ErrorPanel";

export function Field({
  label,
  field,
  error,
  hint,
  children,
}: {
  label: string;
  field: string;
  error: unknown;
  hint?: string;
  children: ReactNode;
}) {
  return (
    <label className="field">
      <span className="field-label">
        {label} <code className="muted small">{field}</code>
      </span>
      {children}
      {hint && <span className="muted small">{hint}</span>}
      <FieldMessages error={error} field={field} />
    </label>
  );
}
