/**
 * The frame every page sits in: grouped navigation, a top bar, and the page's own header.
 *
 * Navigation is grouped rather than a flat list because the sections answer different
 * questions — diagnosing one learner, inspecting the graph, validating a curriculum — and a
 * flat list of six would make them look interchangeable.
 */

import type { ReactNode } from "react";

import { cx } from "@shared/lib/cx";

import styles from "./AppShell.module.css";

export interface NavItem {
  readonly route: string;
  readonly label: string;
  readonly glyph: string;
}

export interface NavGroup {
  readonly heading: string;
  readonly items: readonly NavItem[];
}

export interface AppShellProps {
  readonly groups: readonly NavGroup[];
  readonly route: string;
  readonly title: string;
  readonly subtitle?: string;
  readonly toolbar?: ReactNode;
  readonly children: ReactNode;
}

export function AppShell({
  groups,
  route,
  title,
  subtitle,
  toolbar,
  children,
}: AppShellProps) {
  return (
    <div className={styles.shell}>
      <aside className={styles.sidebar}>
        <div className={styles.brand}>
          <span className={styles.mark} aria-hidden="true">
            KD
          </span>
          <span className={styles.brandName}>Knowledge Dependency</span>
        </div>

        <nav className={styles.nav} aria-label="Sections">
          {groups.map((group) => (
            <div key={group.heading} className={styles.group}>
              <p className={styles.groupHeading}>{group.heading}</p>
              {group.items.map((item) => {
                const current = item.route === route;
                return (
                  <a
                    key={item.route}
                    href={`#${item.route}`}
                    className={cx(styles.navLink, current && styles.navLinkCurrent)}
                    aria-current={current ? "page" : undefined}
                  >
                    <span className={styles.navGlyph} aria-hidden="true">
                      {item.glyph}
                    </span>
                    {item.label}
                  </a>
                );
              })}
            </div>
          ))}
        </nav>

        <p className={styles.footnote}>
          Junyi Academy 2015 &middot; REB CBC S1&ndash;S3
        </p>
      </aside>

      <div className={styles.main}>
        <header className={styles.topbar}>
          <div>
            <h1 className={styles.title}>{title}</h1>
            {subtitle !== undefined ? <p className={styles.subtitle}>{subtitle}</p> : null}
          </div>
          {toolbar !== undefined ? <div className={styles.toolbar}>{toolbar}</div> : null}
        </header>

        <div className={styles.content}>{children}</div>
      </div>
    </div>
  );
}
