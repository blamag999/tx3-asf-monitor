/**
 * Cockpit 337 theme synchronization for extension iframes.
 * Mirrors pkg/lib/cockpit-dark-theme.ts without touching APT-owned files.
 */

function applyTheme(styleOverride) {
  let style = styleOverride;
  if (!style) {
    try {
      style = window.localStorage.getItem("shell:style") || "auto";
    } catch {
      style = "auto";
    }
  }
  const prefersDark = Boolean(
    typeof window !== "undefined" &&
      window.matchMedia &&
      window.matchMedia("(prefers-color-scheme: dark)").matches
  );
  const dark = style === "dark" || (style === "auto" && prefersDark);
  if (typeof document !== "undefined" && document.documentElement) {
    document.documentElement.classList.toggle("pf-v6-theme-dark", dark);
  }
}

if (typeof window !== "undefined") {
  window.addEventListener("storage", (event) => {
    if (event.key === "shell:style") {
      applyTheme();
    }
  });

  window.addEventListener("cockpit-style", (event) => {
    if (event && event.detail && typeof event.detail.style === "string") {
      applyTheme(event.detail.style);
    }
  });

  if (window.matchMedia) {
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    if (typeof mq.addEventListener === "function") {
      mq.addEventListener("change", () => applyTheme());
    }
  }

  applyTheme();
}

export { applyTheme };
