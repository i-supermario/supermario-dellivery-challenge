import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import "./styles.css";
import Home from "./pages/Home";
import Login from "./pages/Login";
import OpsLayout from "./pages/OpsLayout";
import OpsList from "./pages/OpsList";
import OpsConversation from "./pages/OpsConversation";
import Metrics from "./pages/Metrics";
import Chat from "./pages/Chat";
import OpsBrands from "./pages/OpsBrands";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/login" element={<Login />} />
        <Route path="/chat/:id" element={<Chat />} />
        <Route path="/ops" element={<OpsLayout />}>
          <Route index element={<OpsList />} />
          <Route path="c/:id" element={<OpsConversation />} />
          <Route path="metrics" element={<Metrics />} />
          <Route path="brands" element={<OpsBrands />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  </StrictMode>,
);
