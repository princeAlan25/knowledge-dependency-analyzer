/**
 * The application shell.
 *
 * The route lives in the URL hash rather than in component state, because a lecturer sent a
 * link to the review screen should land on it, and because a reload part way through a review
 * should not return them to the dashboard.
 *
 * No routing library. Static routes need a lookup and a `hashchange` listener; a dependency
 * here would be more code to justify at a defence than it saves. When there is nesting, params
 * or guards to handle, that reasoning changes.
 */

import { useEffect, useState } from "react";

import { AppShell, type NavGroup } from "@app/AppShell";
import { CurriculumPage } from "@pages/CurriculumPage";
import { CurriculumReviewPage } from "@pages/CurriculumReviewPage";
import { DashboardPage } from "@pages/DashboardPage";
import { EnrolPage } from "@pages/EnrolPage";
import { EvaluationPage } from "@pages/EvaluationPage";
import { LearnerWorkspacePage } from "@pages/LearnerWorkspacePage";
import { RecordPage } from "@pages/RecordPage";

const ROUTES = {
  "#/": {
    title: "Diagnosis",
    subtitle: "Trace a learner's failure back to the earliest prerequisite they have not mastered",
    element: <DashboardPage />,
  },
  "#/learner": {
    title: "Learners",
    subtitle: "Open as many as you are working with; everything recorded about each, in one place",
    element: <LearnerWorkspacePage />,
  },
  "#/enrol": {
    title: "Add a learner",
    subtitle: "A code you choose and the class they are in — nothing that identifies them",
    element: <EnrolPage />,
  },
  "#/record": {
    title: "Record answers",
    subtitle: "The evidence every estimate in this system is computed from",
    element: <RecordPage />,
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
  "#/evaluation": {
    title: "How well it works",
    subtitle: "Measured results, each with the run that produced it",
    element: <EvaluationPage />,
  },
} as const;

type Route = keyof typeof ROUTES;

const NAV: readonly NavGroup[] = [
  {
    heading: "Learners",
    items: [
      { route: "/enrol", label: "Add a learner", glyph: "＋" },
      { route: "/record", label: "Record answers", glyph: "✎" },
    ],
  },
  {
    heading: "Diagnose",
    items: [
      { route: "/", label: "Diagnosis", glyph: "◎" },
      { route: "/learner", label: "Learners", glyph: "◍" },
    ],
  },
  {
    heading: "Curriculum",
    items: [
      { route: "/curriculum", label: "Model's suggestions", glyph: "◈" },
      { route: "/review", label: "Check the suggestions", glyph: "✓" },
    ],
  },
  {
    heading: "Evidence",
    items: [{ route: "/evaluation", label: "How well it works", glyph: "◉" }],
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
