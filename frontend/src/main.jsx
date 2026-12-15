import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App";
import { AuthProvider } from "./lib/auth";
import { MetaProvider } from "./lib/meta";
import { ToastProvider } from "./lib/toast";
import "./index.css";

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <MetaProvider>
          <ToastProvider>
            <App />
          </ToastProvider>
        </MetaProvider>
      </AuthProvider>
    </BrowserRouter>
  </StrictMode>
);
