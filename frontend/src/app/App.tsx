/**
 * The application shell.
 *
 * Two pages, so there is something to route between. The route lives in the URL hash rather
 * than in component state, because a lecturer sent a link to the review screen should land on
 * it, and because a reload part way through a review should not return them to the dashboard.
 *
 * No routing library. Two static routes need a lookup and a `hashchange` listener; a
 * dependency here would be more code to justify at a defence than it saves. When there is
 * nesting, params or guards to handle, that reasoning changes.
 */

import { useEffect, useState } from "react";

import { AppShell, type NavGroup } from "@app/AppShell";
import { CurriculumPage } from "@pages/CurriculumPage";
import { CurriculumReviewPage } from "@pages/CurriculumReviewPage";
import { DashboardPage } from "@pages/DashboardPage";
import { LearnerPage } from "@pages/LearnerPage";

const ROUTES = {
  "#/": {
    title: "Diagnosis",
    subtitle: "Trace a learner's failure back to the earliest prerequisite they have not mastered",
    element: <DashboardPage />,
  },
  "#/learner": {
    title: "Learner profile",
    subtitle: "Everything observed about one learner, in the order it happened",
    element: <LearnerPage />,
  },
  "#/curriculum": {
    title: "Curriculum from a language model",
    subtitle: "What the model suggested for this part of the syllabus, and how sure it was",
    element: <CurriculumPage />,
  },
  "#/review": {
    title: "Check the suggestions",
    subtitle: "Decide, one at a time, whether each suggested order is right",
    element: <CurriculumReviewPage />,
  },
} as const;

type Route = keyof typeof ROUTES;

const NAV: readonly NavGroup[] = [
  {
    heading: "Diagnose",
    items: [
      { route: "/", label: "Diagnosis", glyph: "◎" },
      { route: "/learner", label: "Learner profile", glyph: "◍" },
    ],
  },
  {
    heading: "Curriculum",
    items: [
      { route: "/curriculum", label: "Model's suggestions", glyph: "◈" },
      { route: "/review", label: "Check the suggestions", glyph: "✓" },
    ],
  },
];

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

  const page = ROUTES[route];

  return (
    <AppShell
      groups={NAV}
      route={route.slice(1)}
      title={page.title}
      subtitle={page.subtitle}
    >
      {page.element}
    </AppShell>
  );
}
