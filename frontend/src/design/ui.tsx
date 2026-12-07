import { useEffect, useId, useRef, type ReactNode } from "react";
import "./ui.css";

export function IconWarning() {
  return (
    <svg
      className="icon"
      viewBox="0 0 24 24"
      width="24"
      height="24"
      aria-hidden="true"
    >
      <path
        fill="currentColor"
        d="M12 3 2 20h20L12 3zm1 13h-2v-2h2v2zm0-4h-2V9h2v3z"
      />
    </svg>
  );
}

export function IconLock() {
  return (
    <svg
      className="icon"
      viewBox="0 0 24 24"
      width="24"
      height="24"
      aria-hidden="true"
    >
      <path
        fill="currentColor"
        d="M7 10V8a5 5 0 0 1 10 0v2h1v11H6V10h1zm2 0h6V8a3 3 0 0 0-6 0v2z"
      />
    </svg>
  );
}

export function Button({
  children,
  variant = "default",
  block = false,
  type = "button",
  disabled = false,
  onClick,
}: {
  children: ReactNode;
  variant?: "default" | "primary";
  block?: boolean;
  type?: "button" | "submit";
  disabled?: boolean;
  onClick?: () => void;
}) {
  return (
    <button
      type={type}
      className={`btn ${variant === "primary" ? "btn-primary" : ""} ${block ? "btn-block" : ""}`}
      disabled={disabled}
      onClick={onClick}
    >
      {children}
    </button>
  );
}

export function TextField({
  id,
  label,
  value,
  onChange,
  hint,
  error,
  inputMode = "text",
  type = "text",
}: {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  hint?: string;
  error?: string;
  inputMode?: "text" | "numeric" | "tel";
  type?: "text" | "password";
}) {
  const hintId = useId();
  const errorId = useId();
  const described = [hint ? hintId : "", error ? errorId : ""]
    .filter(Boolean)
    .join(" ");
  return (
    <label className="field" htmlFor={id}>
      <span>{label}</span>
      <input
        id={id}
        type={type}
        value={value}
        inputMode={inputMode}
        aria-invalid={error ? true : undefined}
        aria-describedby={described || undefined}
        onChange={(event) => onChange(event.target.value)}
      />
      {hint ? (
        <span className="hint" id={hintId}>
          {hint}
        </span>
      ) : null}
      {error ? (
        <span className="field-error" id={errorId}>
          <IconWarning /> {error}
        </span>
      ) : null}
    </label>
  );
}

export function SelectField({
  id,
  label,
  value,
  onChange,
  options,
}: {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: { value: string; label: string }[];
}) {
  return (
    <label className="field" htmlFor={id}>
      <span>{label}</span>
      <select
        id={id}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      >
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  );
}

export function SwitchField({
  label,
  hint,
  checked,
  onChange,
}: {
  label: string;
  hint?: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
}) {
  const id = useId();
  const hintId = useId();
  return (
    <button
      type="button"
      className="switch"
      role="switch"
      aria-checked={checked}
      aria-labelledby={id}
      aria-describedby={hint ? hintId : undefined}
      onClick={() => onChange(!checked)}
    >
      <span id={id}>{label}</span>
      {hint ? (
        <span className="hint" id={hintId}>
          {hint}
        </span>
      ) : null}
    </button>
  );
}

export function Card({
  title,
  stamp,
  children,
}: {
  title: string;
  stamp?: string;
  children: ReactNode;
}) {
  return (
    <section className="card stack">
      <h2>{title}</h2>
      {stamp ? <p className="stamp">{stamp}</p> : null}
      {children}
    </section>
  );
}

export function DataTable({
  caption,
  columns,
  rows,
  empty,
}: {
  caption: string;
  columns: string[];
  rows: string[][];
  empty: string;
}) {
  return (
    <table>
      <caption className="sr-only">{caption}</caption>
      <thead>
        <tr>
          {columns.map((column) => (
            <th key={column} scope="col">
              {column}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.length === 0 ? (
          <tr>
            <td colSpan={columns.length}>{empty}</td>
          </tr>
        ) : (
          rows.map((row) => (
            <tr key={row.join("|")}>
              {row.map((cell, index) => (
                <td key={`${row[0]}-${index}`}>{cell}</td>
              ))}
            </tr>
          ))
        )}
      </tbody>
    </table>
  );
}

export function StatusBlock({
  kind,
  title,
  action,
  onAction,
}: {
  kind: "loading" | "error" | "empty";
  title: string;
  action?: string;
  onAction?: () => void;
}) {
  return (
    <div
      className="status"
      role={kind === "error" ? "alert" : "status"}
      aria-busy={kind === "loading"}
    >
      {kind === "error" ? <IconWarning /> : null}
      <p>{title}</p>
      {action && onAction ? <Button onClick={onAction}>{action}</Button> : null}
    </div>
  );
}

export function Warning({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <div className="warning warning-danger" role="status">
      <IconWarning />
      <div>
        <strong>{title}</strong>
        <p>{children}</p>
      </div>
    </div>
  );
}

export function HelpTip({
  label,
  title,
  children,
  href,
}: {
  label: string;
  title: string;
  children: ReactNode;
  href: string;
}) {
  return (
    <aside className="help-pop" aria-label={title}>
      <h2>{title}</h2>
      <p>{children}</p>
      <a href={href}>{label}</a>
    </aside>
  );
}

export function PrivacyMark({ label }: { label: string }) {
  return (
    <p className="privacy-mark cluster">
      <IconLock />
      <span>{label}</span>
    </p>
  );
}

export function NoticeBanner({ children }: { children: ReactNode }) {
  return (
    <div className="banner" role="status">
      <IconWarning />
      <p>{children}</p>
    </div>
  );
}

export function Modal({
  title,
  open,
  closeLabel,
  onClose,
  children,
}: {
  title: string;
  open: boolean;
  closeLabel: string;
  onClose: () => void;
  children: ReactNode;
}) {
  const titleId = useId();
  const closeRef = useRef<HTMLButtonElement>(null);
  const onCloseRef = useRef(onClose);
  useEffect(() => {
    onCloseRef.current = onClose;
  });
  useEffect(() => {
    if (!open) {
      return;
    }
    closeRef.current?.focus();
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") {
        onCloseRef.current();
      }
    }
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open]);
  if (!open) {
    return null;
  }
  return (
    <div className="modal-backdrop">
      <div
        className="modal-card"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
      >
        <h2 id={titleId}>{title}</h2>
        {children}
        <button ref={closeRef} type="button" className="btn" onClick={onClose}>
          {closeLabel}
        </button>
      </div>
    </div>
  );
}

export function ToastRegion({
  message,
  dismissLabel,
  onDismiss,
}: {
  message: string | null;
  dismissLabel: string;
  onDismiss: () => void;
}) {
  if (!message) {
    return null;
  }
  return (
    <div className="toast-region">
      <div className="toast" role="status">
        <p>{message}</p>
        <Button onClick={onDismiss}>{dismissLabel}</Button>
      </div>
    </div>
  );
}
