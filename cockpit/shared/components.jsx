import React from "react";
import {
  Alert,
  Button,
  Label,
  Modal,
  ModalBody,
  ModalFooter,
  ModalHeader,
  Page,
  PageSection,
  Spinner,
  Toolbar,
  ToolbarContent,
  ToolbarItem,
} from "@patternfly/react-core";

export function Tx3Page({ title, subtitle, actions, children }) {
  return (
    <Page>
      <PageSection variant="light">
        <Toolbar>
          <ToolbarContent>
            <ToolbarItem>
              <div>
                <h1 className="pf-v6-c-title pf-m-2xl">{title}</h1>
                {subtitle ? <p className="pf-v6-u-color-200">{subtitle}</p> : null}
              </div>
            </ToolbarItem>
            {actions ? (
              <ToolbarItem align={{ default: "alignEnd" }}>{actions}</ToolbarItem>
            ) : null}
          </ToolbarContent>
        </Toolbar>
      </PageSection>
      <PageSection>{children}</PageSection>
    </Page>
  );
}

const STATE_COLOR = {
  ok: "green",
  active: "green",
  applied: "green",
  online: "green",
  running: "blue",
  partial: "orange",
  unmanaged: "orange",
  stale: "orange",
  not_applied: "grey",
  inactive: "grey",
  unsupported: "grey",
  missing: "grey",
  offline: "red",
  failed: "red",
  error: "red",
};

export function StatusLabel({ state, text }) {
  const color = STATE_COLOR[state] || "grey";
  return (
    <Label color={color} isCompact>
      {text || state || "unknown"}
    </Label>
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
        <Button
          variant={variant}
          onClick={onConfirm}
          isDisabled={isBusy}
          isLoading={isBusy}
        >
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
