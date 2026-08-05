/**
 * A status pill.
 *
 * Status colours never carry meaning alone: every badge ships a glyph and a text label, which
 * is the documented mitigation for `warning` sitting below 3:1 on the light surface, and what
 * keeps the meaning available to a reader who cannot separate the hues.
 */

import styles from "./Badge.module.css";

export type BadgeTone = "good" | "warning" | "critical" | "neutral" | "accent";

export interface BadgeProps {
  readonly tone: BadgeTone;
  readonly children: string;
}

const GLYPH: Record<BadgeTone, string> = {
  good: "●",
  warning: "▲",
  critical: "■",
  neutral: "○",
  accent: "◆",
};

const TONE_CLASS: Record<BadgeTone, string | undefined> = {
  good: styles.good,
  warning: styles.warning,
  critical: styles.critical,
  neutral: styles.neutral,
  accent: styles.accent,
};

export function Badge({ tone, children }: BadgeProps) {
  return (
    <span className={[styles.badge, TONE_CLASS[tone]].filter(Boolean).join(" ")}>
      <span aria-hidden="true" className={styles.glyph}>
        {GLYPH[tone]}
      </span>
      {children}
    </span>
  );
}
