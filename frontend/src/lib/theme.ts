/**
 * MKC-595: the light/dark switch. Dark is the default (design direction B); the choice is
 * kept in localStorage and applied as the `dark` class on <html> (index.html does it
 * before the first paint).
 */
export type Theme = 'dark' | 'light'

export const THEME_KEY = 'mkc-theme'

export function readTheme(): Theme {
  try {
    return localStorage.getItem(THEME_KEY) === 'light' ? 'light' : 'dark'
  } catch {
    return 'dark'
  }
}

export function applyTheme(theme: Theme): void {
  document.documentElement.classList.toggle('dark', theme === 'dark')
  try {
    localStorage.setItem(THEME_KEY, theme)
  } catch {
    // Storage blocked (private window): the theme still applies for this page.
  }
}
