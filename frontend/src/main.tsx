import React, { useEffect, useState } from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import { AccountGate } from "./features/account/AccountGate";
import "./styles.css";

function DevelopmentConnectionNotice() {
  const [disconnected, setDisconnected] = useState(false);
  useEffect(() => {
    if (!import.meta.hot) return;
    const disconnectedHandler = () => setDisconnected(true);
    const connectedHandler = () => setDisconnected(false);
    import.meta.hot.on("vite:ws:disconnect", disconnectedHandler);
    import.meta.hot.on("vite:ws:connect", connectedHandler);
    return () => {
      import.meta.hot?.off("vite:ws:disconnect", disconnectedHandler);
      import.meta.hot?.off("vite:ws:connect", connectedHandler);
    };
  }, []);
  return disconnected ? <div className="dev-connection-notice" role="status">Koneksi ke server frontend terputus. Periksa terminal AVYRA dan jalankan kembali ./dev.sh jika server berhenti.</div> : null;
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    {import.meta.env.DEV && <DevelopmentConnectionNotice />}
    {import.meta.env.VITE_AVYRA_MULTIUSER === "true" ? <AccountGate><App /></AccountGate> : <App />}
  </React.StrictMode>,
);
