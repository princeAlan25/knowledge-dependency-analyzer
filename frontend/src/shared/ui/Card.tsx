import type { ReactNode } from "react";

import { cx } from "@shared/lib/cx";

import styles from "./Card.module.css";

export interface CardProps {
  readonly title?: string;
  readonly subtitle?: string;
  readonly action?: ReactNode;
  readonly children: ReactNode;
  readonly className?: string;
  readonly padded?: boolean;
}

export function Card({
  title,
  subtitle,
  action,
  children,
  className,
  padded = true,
}: CardProps) {
  return (
    <section className={cx(styles.card, className)}>
      {title !== undefined ? (
        <header className={styles.header}>
          <div>
            <h2 className={styles.title}>{title}</h2>
            {subtitle !== undefined ? <p className={styles.subtitle}>{subtitle}</p> : null}
          </div>
          {action}
        </header>
      ) : null}
      <div className={cx(padded ? styles.body : styles.flush)}>{children}</div>
    </section>
  );
}
