import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import { AccountGate } from "./features/account/AccountGate";
import "./styles.css";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    {import.meta.env.VITE_AVYRA_MULTIUSER === "true" ? <AccountGate><App /></AccountGate> : <App />}
  </React.StrictMode>,
);
