export const THEME_STORAGE_KEY = "kutsail.theme.v1";

export const THEME_VARIABLES = [
  { name: "--app-bg", label: "Background" },
  { name: "--app-surface", label: "Surface" },
  { name: "--app-surface-raised", label: "Raised surface" },
  { name: "--app-border", label: "Border" },
  { name: "--app-text", label: "Text" },
  { name: "--app-muted", label: "Muted text" },
  { name: "--app-accent", label: "Accent" },
  { name: "--app-accent-hover", label: "Accent hover" },
] as const;

export type ThemeVariable = typeof THEME_VARIABLES[number]["name"];
export type ThemeValues = Partial<Record<ThemeVariable, string>>;
export interface ServerTheme { id: string; name: string; variables: ThemeValues }
export interface ThemeSelection { themeId: string; themeVariables: ThemeValues; overrides: ThemeValues }

const names = new Set<string>(THEME_VARIABLES.map(({ name }) => name));
const hexColor = /^#(?:[0-9a-f]{3}|[0-9a-f]{4}|[0-9a-f]{6}|[0-9a-f]{8})$/i;

export function validVariables(value: unknown): ThemeValues | null {
  if (!value || typeof value !== "object" || Array.isArray(value)) return null;
  const result: ThemeValues = {};
  for (const [name, color] of Object.entries(value)) {
    if (!names.has(name) || typeof color !== "string" || !hexColor.test(color)) return null;
    result[name as ThemeVariable] = color;
  }
  return result;
}

export function generatedVariables(content: string): ThemeValues | null {
  try {
    const values = validVariables(JSON.parse(content));
    return values && Object.keys(values).length ? values : null;
  } catch {
    return null;
  }
}

export function validServerThemes(value: unknown): ServerTheme[] {
  if (!Array.isArray(value)) return [];
  return value.flatMap((item: unknown) => {
    if (!item || typeof item !== "object") return [];
    const theme = item as Record<string, unknown>;
    const variables = validVariables(theme.variables);
    if (typeof theme.id !== "string" || !/^[a-zA-Z0-9_-]{1,128}$/.test(theme.id) ||
        typeof theme.name !== "string" || !theme.name.trim() || theme.name.length > 100 || !variables) return [];
    return [{ id: theme.id, name: theme.name, variables }];
  });
}

export function defaultTheme(): ThemeSelection {
  return { themeId: "", themeVariables: {}, overrides: {} };
}

export function loadTheme(): ThemeSelection {
  try {
    const raw = localStorage.getItem(THEME_STORAGE_KEY);
    if (!raw || raw.length > 4096) return defaultTheme();
    const value: unknown = JSON.parse(raw);
    if (!value || typeof value !== "object" || Array.isArray(value)) return defaultTheme();
    const saved = value as Record<string, unknown>;
    const themeVariables = validVariables(saved.themeVariables);
    const overrides = validVariables(saved.overrides);
    if (typeof saved.themeId !== "string" || !/^[a-zA-Z0-9_-]{0,128}$/.test(saved.themeId) ||
        !themeVariables || !overrides || (!saved.themeId && Object.keys(themeVariables).length)) return defaultTheme();
    return { themeId: saved.themeId, themeVariables, overrides };
  } catch {
    return defaultTheme();
  }
}

export function saveTheme(selection: ThemeSelection): boolean {
  try {
    localStorage.setItem(THEME_STORAGE_KEY, JSON.stringify(selection));
    return true;
  } catch {
    return false;
  }
}

export function resetTheme(): boolean {
  try {
    localStorage.removeItem(THEME_STORAGE_KEY);
    return true;
  } catch {
    return false;
  }
}

export function applyTheme(selection: ThemeSelection): void {
  const theme = validVariables(selection.themeVariables);
  const overrides = validVariables(selection.overrides);
  const values = { ...(theme ?? {}), ...(overrides ?? {}) };
  for (const { name } of THEME_VARIABLES) {
    const value = values[name];
    if (value) document.documentElement.style.setProperty(name, value);
    else document.documentElement.style.removeProperty(name);
  }
}
