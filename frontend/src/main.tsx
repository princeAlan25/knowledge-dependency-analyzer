import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

// Bundled rather than fetched from a font CDN. A defence runs on one machine and cannot depend
// on a third party answering, and Roboto is not installed on Windows - so a font stack merely
// naming it would fall back to Segoe UI and change nothing.
//
// The variable face carries every weight from 100 to 900 in one file, 44 KB for the Latin
// subset, and the browser fetches only the subsets the page uses.
import "@fontsource-variable/roboto/wght.css";
import "@fontsource/roboto-mono/400.css";
import "@fontsource/roboto-mono/500.css";

import { App } from "@app/App";
import "@app/styles.css";

const container = document.getElementById("root");
if (!container) throw new Error("index.html is missing the #root container");

createRoot(container).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
