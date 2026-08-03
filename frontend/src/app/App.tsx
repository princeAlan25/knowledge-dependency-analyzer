/**
 * The application shell.
 *
 * Two pages, so there is now something to route between. The route lives in the URL hash
 * rather than in component state, because a lecturer sent a link to the review screen should
 * land on it, and because a reload part way through a review should not return them to the
 * dashboard.
 *
 * No routing library. Two static routes need a lookup and a `hashchange` listener; a
 * dependency here would be more code to justify at a defence than it saves. When there is
 * nesting, params or guards to handle, that reasoning changes.
 */

import { useEffect, useState } from "react";

import { CurriculumReviewPage } from "@pages/CurriculumReviewPage";
import { DashboardPage } from "@pages/DashboardPage";

import styles from "./App.module.css";

const ROUTES = {
  "#/review": { label: "Curriculum review", element: <CurriculumReviewPage /> },
  "#/": { label: "Diagnosis", element: <DashboardPage /> },
} as const;

type Route = keyof typeof ROUTES;

function currentRoute(): Route {
  const hash = window.location.hash;
  return hash in ROUTES ? (hash as Route) : "#/";
}

export function App() {
  const [route, setRoute] = useState<Route>(currentRoute);

  useEffect(() => {
    const onChange = () => {
      setRoute(currentRoute());
    };
    window.addEventListener("hashchange", onChange);
    return () => {
      window.removeEventListener("hashchange", onChange);
    };
  }, []);

  return (
    <>
      <nav className={styles.nav} aria-label="Sections">
        {(Object.keys(ROUTES) as Route[]).map((path) => (
          <a
            key={path}
            href={path}
            className={route === path ? styles.active : undefined}
            aria-current={route === path ? "page" : undefined}
          >
            {ROUTES[path].label}
          </a>
        ))}
      </nav>
      {ROUTES[route].element}
    </>
  );
}
