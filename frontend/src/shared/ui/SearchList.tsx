/**
 * Pick something from a list you can search, rather than type an identifier you must recall.
 *
 * Both screens previously demanded an exact learner id or component name up front, which only
 * works for someone who already knows the answer. This is the fix: everything available is
 * visible, filtering is immediate, and each row can carry a second line of context so the
 * choice is made on meaning rather than on a string.
 *
 * The list is capped and says how many it is not showing. Rendering 835 rows is slow and
 * unreadable, and silently truncating would let someone conclude a component does not exist.
 */

import { useMemo, useState } from "react";

import { cx } from "@shared/lib/cx";

import styles from "./SearchList.module.css";

export interface SearchOption {
  readonly id: string;
  readonly label: string;
  // Explicitly `| undefined`: callers build these with a conditional, and under
  // exactOptionalPropertyTypes an absent key and an undefined value are different types.
  readonly detail?: string | undefined;
  readonly badge?: string | undefined;
}

export interface SearchListProps {
  readonly label: string;
  readonly options: readonly SearchOption[];
  readonly selected: string | null;
  readonly onSelect: (id: string) => void;
  readonly placeholder?: string;
  readonly emptyMessage?: string;
  readonly limit?: number;
}

export function SearchList({
  label,
  options,
  selected,
  onSelect,
  placeholder = "Type to search…",
  emptyMessage = "Nothing matches that.",
  limit = 40,
}: SearchListProps) {
  const [query, setQuery] = useState("");

  const matches = useMemo(() => {
    const needle = query.trim().toLowerCase();
    if (needle === "") return options;
    return options.filter(
      (option) =>
        option.label.toLowerCase().includes(needle) ||
        (option.detail ?? "").toLowerCase().includes(needle),
    );
  }, [options, query]);

  const shown = matches.slice(0, limit);
  const hidden = matches.length - shown.length;

  return (
    <div className={styles.wrap}>
      <label className={styles.field}>
        <span className={styles.label}>{label}</span>
        <input
          type="search"
          value={query}
          placeholder={placeholder}
          onChange={(event) => {
            setQuery(event.target.value);
          }}
        />
      </label>

      {shown.length === 0 ? (
        <p className={styles.empty}>{emptyMessage}</p>
      ) : (
        <ul className={styles.list}>
          {shown.map((option) => (
            <li key={option.id}>
              <button
                type="button"
                className={cx(styles.option, option.id === selected && styles.current)}
                onClick={() => {
                  onSelect(option.id);
                }}
                aria-current={option.id === selected ? "true" : undefined}
              >
                <span className={styles.optionMain}>
                  <span className={styles.optionLabel}>{option.label}</span>
                  {option.detail !== undefined ? (
                    <span className={styles.optionDetail}>{option.detail}</span>
                  ) : null}
                </span>
                {option.badge !== undefined ? (
                  <span className={styles.optionBadge}>{option.badge}</span>
                ) : null}
              </button>
            </li>
          ))}
        </ul>
      )}

      {hidden > 0 ? (
        <p className={styles.more}>
          {hidden} more match{hidden === 1 ? "" : "es"} — keep typing to narrow it down.
        </p>
      ) : null}
    </div>
  );
}
