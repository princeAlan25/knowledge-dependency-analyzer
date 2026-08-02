/**
 * The application shell.
 *
 * There is one route, so there is no router. The student practice flow is the next page to
 * arrive; a router goes in when there is a second thing to route to.
 */

import { DashboardPage } from "@pages/DashboardPage";

export function App() {
  return <DashboardPage />;
}
