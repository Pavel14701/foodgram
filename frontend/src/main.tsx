import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router";
import { QueryProvider } from "./di/QueryProvider";
import { PortsProvider } from "./di/provider";
import App from "./App";
import "./index.css";

const container = document.getElementById("root");
if (container === null) {
  throw new Error("#root not found");
}

createRoot(container).render(
  <StrictMode>
    <PortsProvider>
      <QueryProvider>
        <BrowserRouter>
          <App />
        </BrowserRouter>
      </QueryProvider>
    </PortsProvider>
  </StrictMode>,
);
