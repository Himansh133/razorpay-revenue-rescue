// Neumorphic (Soft UI) Token Definitions mapping to CSS variables
export const TOKENS = {
  colors: {
    bg: 'var(--bg-color)',
    foreground: 'var(--text-primary)',
    muted: 'var(--text-secondary)',
    accent: 'var(--accent-color)',
    accentHover: 'var(--accent-hover)',
    accentSecondary: 'var(--success-color)', // Success metric / recovered color
  },
  shadows: {
    extruded: 'shadow-neu-extruded',
    extrudedHover: 'shadow-neu-extruded-hover',
    extrudedSmall: 'shadow-neu-extruded-small',
    inset: 'shadow-neu-inset',
    insetDeep: 'shadow-neu-inset-deep',
    insetSmall: 'shadow-neu-inset-small',
  },
  radius: {
    container: 'rounded-2xl',
    button: 'rounded-lg',
    inner: 'rounded-md',
    pill: 'rounded-md',
  },
  focus: 'focus:outline-none focus:ring-2 focus:ring-brand',
};
