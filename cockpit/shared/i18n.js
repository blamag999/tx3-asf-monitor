export function detectLanguage() {
  if (typeof window !== "undefined" && window.cockpit?.language) {
    return window.cockpit.language.startsWith("vi") ? "vi" : "en";
  }
  if (typeof navigator !== "undefined" && navigator.language?.startsWith("vi")) {
    return "vi";
  }
  return "en";
}

export function createTranslator(dict, lang) {
  const table = dict[lang] || dict.en || {};
  return (key, fallback) => table[key] ?? dict.en?.[key] ?? fallback ?? key;
}
