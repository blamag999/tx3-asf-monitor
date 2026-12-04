import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  Alert,
  Button,
  Label,
  Modal,
  ModalBody,
  ModalFooter,
  ModalHeader,
  Spinner,
} from "@patternfly/react-core";
import "./v5.css";

export function V5Workspace({ children }) {
  return <div className="tx3-workspace">{children}</div>;
}

export function V5Header({ title, meta, actions }) {
  return (
    <div className="tx3-head">
      <h1>
        {title}
        {meta ? <small className="tx3-muted"> · {meta}</small> : null}
      </h1>
      {actions ? <div className="tx3-toolbar">{actions}</div> : null}
    </div>
  );
}

export function V5Card({ title, extra, children, className = "" }) {
  return (
    <section className={`tx3-card ${className}`.trim()}>
      {title || extra ? (
        <div className="tx3-row" style={{ marginBottom: "12px" }}>
          {title ? <h2 style={{ margin: 0 }}>{title}</h2> : <span />}
          {extra || null}
        </div>
      ) : null}
      {children}
    </section>
  );
}

export function V5MetricBar({ value }) {
  const pct = typeof value === "number" && Number.isFinite(value) ? Math.max(0, Math.min(100, value)) : 0;
  return (
    <div className="tx3-bar" aria-hidden="true">
      <i style={{ width: `${pct}%` }} />
    </div>
  );
}

export function V5KV({ label, value }) {
  return (
    <div className="tx3-kv">
      <span>{label}</span>
      <span>{value ?? "—"}</span>
    </div>
  );
}

export function StatusBadge({ state, text }) {
  const s = String(state || "").toLowerCase();
  let cls = "state-off";
  let icon = "●";
  if (["ok", "active", "applied", "online", "healthy", "installed", "connected"].includes(s)) {
    cls = "state-on";
    icon = "●";
  } else if (["running", "activating"].includes(s)) {
    cls = "state-running";
    icon = "◌";
  } else if (["warning", "stale", "partial", "update available"].includes(s)) {
    cls = "state-warning";
    icon = "▲";
  } else if (["error", "failed"].includes(s)) {
    cls = "state-error";
    icon = "×";
  }
  return (
    <span className={`tx3-status ${cls}`}>
      <span aria-hidden="true">{icon}</span>
      <span>{text || state || "Unavailable"}</span>
    </span>
  );
}

export function StatusLabel({ state, text }) {
  return <StatusBadge state={state} text={text} />;
}

export function ActionMenu({ items, label = "⋮", ariaLabel = "More actions" }) {
  const [open, setOpen] = useState(false);
  const [pos, setPos] = useState({ left: 0, top: 0 });
  const btnRef = useRef(null);
  const menuRef = useRef(null);

  const close = useCallback(() => setOpen(false), []);

  useEffect(() => {
    if (!open) return;
    const onDocClick = (e) => {
      if (btnRef.current?.contains(e.target)) return;
      if (menuRef.current?.contains(e.target) && !e.target.closest("button")) return;
      close();
    };
    const onKey = (e) => {
      if (e.key === "Escape") {
        close();
        btnRef.current?.focus();
      }
    };
    const onScroll = (e) => {
      if (!menuRef.current?.contains(e.target)) close();
    };
    document.addEventListener("click", onDocClick);
    document.addEventListener("keydown", onKey);
    window.addEventListener("resize", close);
    window.addEventListener("scroll", onScroll, true);
    return () => {
      document.removeEventListener("click", onDocClick);
      document.removeEventListener("keydown", onKey);
      window.removeEventListener("resize", close);
      window.removeEventListener("scroll", onScroll, true);
    };
  }, [open, close]);

  const toggle = () => {
    if (open) {
      close();
      return;
    }
    const r = btnRef.current?.getBoundingClientRect();
    if (r) {
      const w = 190;
      const h = Math.min(260, items.length * 36 + 12);
      const left = Math.max(8, Math.min(window.innerWidth - w - 8, r.right - w));
      const top = r.bottom + 4 + h <= window.innerHeight - 8 ? r.bottom + 4 : Math.max(8, r.top - h - 4);
      setPos({ left, top });
    }
    setOpen(true);
  };

  return (
    <span className="tx3-menu-wrap">
      <Button
        ref={btnRef}
        variant="plain"
        size="sm"
        aria-label={ariaLabel}
        aria-expanded={open}
        onClick={toggle}
        style={{ minWidth: "32px", padding: "4px 8px" }}
      >
        {label}
      </Button>
      {open ? (
        <div ref={menuRef} className="tx3-menu" style={{ left: `${pos.left}px`, top: `${pos.top}px` }} role="menu">
          {items.map((item, idx) => (
            <button
              key={idx}
              type="button"
              role="menuitem"
              className={item.danger ? "danger" : ""}
              disabled={Boolean(item.disabled)}
              onClick={() => {
                close();
                item.onClick?.();
              }}
            >
              {item.label}
            </button>
          ))}
        </div>
      ) : null}
    </span>
  );
}

export function V5Switch({ checked, disabled, title, ariaLabel, onChange }) {
  return (
    <button
      type="button"
      className={`tx3-switch ${checked ? "on" : ""}`}
      role="switch"
      aria-checked={Boolean(checked)}
      aria-label={ariaLabel}
      title={title || ariaLabel}
      disabled={Boolean(disabled)}
      onClick={() => !disabled && onChange?.(!checked)}
    />
  );
}

export function useFeedback() {
  const [dock, setDock] = useState(null);
  const timerRef = useRef(null);

  const dismiss = useCallback(() => {
    if (timerRef.current) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
    setDock(null);
  }, []);

  const show = useCallback((text, kind = "success") => {
    if (timerRef.current) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
    setDock({ text, kind });
    if (kind === "success" || kind === "info") {
      timerRef.current = setTimeout(() => setDock(null), 5000);
    }
  }, []);

  useEffect(() => () => timerRef.current && clearTimeout(timerRef.current), []);

  return { dock, show, dismiss };
}

export function FeedbackDock({ dock, onDismiss }) {
  if (!dock) return null;
  const icons = { success: "✓", error: "×", warning: "⚠", info: "ℹ", running: "" };
  return (
    <div className="tx3-jobdock" data-kind={dock.kind} role="status">
      {dock.kind === "running" ? (
        <span className="tx3-spinner" aria-hidden="true" />
      ) : (
        <span className="feedback-icon" aria-hidden="true">
          {icons[dock.kind] || "ℹ"}
        </span>
      )}
      <span className="tx3-jobdock-text" aria-live="polite">
        {dock.text}
      </span>
      {dock.kind !== "running" ? (
        <button type="button" className="tx3-jobdock-close" aria-label="Dismiss notification" onClick={onDismiss}>
          ×
        </button>
      ) : null}
    </div>
  );
}

export function ConfirmModal({
  isOpen,
  title,
  body,
  confirmLabel = "Confirm",
  cancelLabel = "Cancel",
  variant = "primary",
  isBusy = false,
  onConfirm,
  onClose,
}) {
  if (!isOpen) return null;
  return (
    <Modal isOpen={isOpen} onClose={onClose} variant="small" aria-label={title}>
      <ModalHeader title={title} />
      <ModalBody>{body}</ModalBody>
      <ModalFooter>
        <Button variant={variant} onClick={onConfirm} isDisabled={isBusy} isLoading={isBusy}>
          {confirmLabel}
        </Button>
        <Button variant="link" onClick={onClose} isDisabled={isBusy}>
          {cancelLabel}
        </Button>
      </ModalFooter>
    </Modal>
  );
}

export function LoadingState({ label = "Loading..." }) {
  return (
    <div style={{ padding: "1.5rem 0", display: "flex", alignItems: "center", gap: "0.75rem" }}>
      <Spinner size="md" aria-label={label} />
      <span>{label}</span>
    </div>
  );
}

export function ErrorAlert({ title, message }) {
  if (!message) return null;
  return (
    <Alert variant="danger" isInline title={title || "Error"} style={{ marginBottom: "1rem" }}>
      {message}
    </Alert>
  );
}

export class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { error: null };
  }

  static getDerivedStateFromError(error) {
    return { error };
  }

  render() {
    if (this.state.error) {
      return (
        <V5Workspace>
          <ErrorAlert
            title="Unexpected error"
            message={this.state.error?.message || "An unexpected UI error occurred."}
          />
        </V5Workspace>
      );
    }
    return this.props.children;
  }
}
