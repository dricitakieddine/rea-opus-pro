// Brand Identity — Reelize
export const brand = {
  name: "Reelize",
  tagline: "Long videos. Short stories.",
  positioning:
    "A premium, local-first AI video clipping platform that analyzes long-form videos, " +
    "identifies high-retention moments, and renders publishable vertical shorts with " +
    "synchronized captions — all without mandatory paid APIs.",
};

// Visual identity
export const colors = {
  // Primary: muted gold
  gold: "#d4af37",
  goldDark: "#b8860b",
  goldLight: "#f3e39d",
  goldBg: "rgba(212, 175, 55, 0.1)",

  // Backgrounds: warm off-white / deep neutrals
  bg: "#0a0a0b",
  surface: "#141415",
  surfaceElev: "#1c1c1d",
  surfaceElev2: "#242425",

  // Borders
  border: "#242425",
  borderHover: "#323233",
  borderFocus: "#d4af37",

  // Text
  text: "#f5f5f5",
  textSecondary: "#a1a1aa",
  textMuted: "#71717a",
  textInverse: "#0a0a0b",

  // Status
  success: "#34d399",
  successBg: "rgba(52, 211, 153, 0.15)",
  successBorder: "rgba(52, 211, 153, 0.35)",
  warning: "#fbbf24",
  warningBg: "rgba(251, 191, 36, 0.15)",
  warningBorder: "rgba(251, 191, 36, 0.35)",
  error: "#f87171",
  errorBg: "rgba(248, 113, 113, 0.15)",
  errorBorder: "rgba(248, 113, 113, 0.35)",
  info: "#60a5fa",
  infoBg: "rgba(96, 165, 250, 0.15)",
  infoBorder: "rgba(96, 165, 250, 0.35)",

  // Radius
  radius: "8px",
  radiusSm: "5px",
  radiusMd: "8px",
  radiusLg: "12px",
  radiusFull: "9999px",

  // Shadows
  shadow: "0 1px 2px 0 rgba(0, 0, 0, 0.5)",
  shadowMd: "0 4px 6px -1px rgba(0, 0, 0, 0.5), 0 2px 4px -2px rgba(0, 0, 0, 0.3)",
  shadowLg: "0 10px 15px -3px rgba(0, 0, 0, 0.5), 0 4px 6px -4px rgba(0, 0, 0, 0.3)",

  // Transitions
  transition: "150ms cubic-bezier(0.4, 0, 0.2, 1)",
  transitionSlow: "300ms cubic-bezier(0.4, 0, 0.2, 1)",
};

// Typography system
export const typography = {
  fontFamily:
    'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif',
  fontMono:
    'ui-monospace, SFMono-Regular, "SF Mono", Consolas, "Liberation Mono", monospace',
  display: "2.5rem font-bold tracking-tight",
  heading: "1.5rem font-semibold tracking-tight",
  subheading: "1.125rem font-medium",
  body: "1rem font-normal",
  small: "0.875rem font-normal",
  caption: "0.75rem font-normal text-textMuted",
  overline: "0.75rem font-semibold tracking-wider uppercase",
};

// Motion variants (Framer Motion)
export const motion = {
  fadeIn: {
    hidden: { opacity: 0 },
    visible: { opacity: 1, transition: { duration: 0.4 } },
  },
  fadeInUp: {
    hidden: { opacity: 0, y: 20 },
    visible: { opacity: 1, y: 0, transition: { duration: 0.5, ease: "easeOut" } },
  },
  staggerContainer: {
    hidden: {},
    visible: {
      opacity: 1,
      transition: { staggerChildren: 0.1, delayChildren: 0.1 },
    },
  },
  cardEnter: {
    hidden: { opacity: 0, y: 10 },
    visible: { opacity: 1, y: 0, transition: { duration: 0.4 } },
  },
  buttonHover: {
    rest: { scale: 1 },
    hover: { scale: 1.02 },
    tap: { scale: 0.98 },
  },
  slideIn: {
    hidden: { x: -20, opacity: 0 },
    visible: { x: 0, opacity: 1, transition: { duration: 0.3 } },
  },
  scaleIn: {
    hidden: { scale: 0.95, opacity: 0 },
    visible: { scale: 1, opacity: 1, transition: { duration: 0.25 } },
  },
};
