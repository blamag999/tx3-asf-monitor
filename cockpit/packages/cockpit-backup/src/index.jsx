import React from "react";
import { createRoot } from "react-dom/client";
import "@patternfly/react-core/dist/styles/base.css";
import "../../../shared/theme.js";
import { ErrorBoundary } from "../../../shared/components.jsx";
import App from "./App.jsx";

const root = createRoot(document.getElementById("root"));
root.render(<ErrorBoundary><App /></ErrorBoundary>);
