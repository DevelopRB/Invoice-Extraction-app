import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App";
import "./index.css";

window.addEventListener("error", (event) => {
  window.invoiceDesk?.reportError({
    message: event.message,
    stack: event.error instanceof Error ? event.error.stack : undefined,
    source: "window",
  });
});

window.addEventListener("unhandledrejection", (event) => {
  const reason = event.reason;
  window.invoiceDesk?.reportError({
    message: reason instanceof Error ? reason.message : String(reason),
    stack: reason instanceof Error ? reason.stack : undefined,
    source: "promise",
  });
});

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </StrictMode>,
);
