import React, { useState, useEffect } from "react";
import { HashRouter, Routes, Route, Navigate } from "react-router-dom";
import Layout from "./components/Layout";
import DashboardPage from "./pages/DashboardPage";
import TaskListPage from "./pages/TaskListPage";
import TaskDetailPage from "./pages/TaskDetailPage";
import WorkflowDetailPage from "./pages/WorkflowDetailPage";
import MemberListPage from "./pages/MemberListPage";
import NotificationPage from "./pages/NotificationPage";
import PartyMemberManagementPage from "./pages/PartyMemberManagementPage";
import TokenUsagePage from "./pages/TokenUsagePage";
import LoginPage from "./pages/LoginPage";
import NotificationToast from "./components/NotificationToast";
import { getToken, clearToken } from "./utils/api";

export default function App() {
  const [authed, setAuthed] = useState(() => !!getToken());
  const [checking, setChecking] = useState(true);
  useEffect(() => {
    const token = getToken();
    if (!token) { setChecking(false); return; }
    fetch('/api/auth/me', {headers: {Authorization: `Bearer ${token}`}})
      .then(async res => { if (!res.ok || (await res.json()).role !== 'admin') { clearToken(); setAuthed(false); } })
      .catch(() => { setAuthed(false); })
      .finally(() => setChecking(false));
  }, []);

  // 监听 token 变化（如在其他标签页登出）
  useEffect(() => {
    const handler = () => setAuthed(!!getToken());
    const expiredHandler = () => setAuthed(false);
    window.addEventListener("storage", handler);
    window.addEventListener("admin-auth-expired", expiredHandler);
    return () => {
      window.removeEventListener("storage", handler);
      window.removeEventListener("admin-auth-expired", expiredHandler);
    };
  }, []);

  const handleLogout = () => {
    clearToken();
    setAuthed(false);
  };

  if (checking) return <div className="p-8">正在验证管理端登录状态…</div>;
  if (!authed) {
    return <LoginPage onLoginSuccess={() => setAuthed(true)} />;
  }

  return (
    <HashRouter>
      <Layout onLogout={handleLogout}>
        <Routes>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/tasks" element={<TaskListPage />} />
          <Route path="/tasks/:id" element={<TaskDetailPage />} />
          <Route path="/workflow/:instanceId" element={<WorkflowDetailPage />} />
          <Route path="/members" element={<MemberListPage />} />
          <Route path="/party-members" element={<PartyMemberManagementPage />} />
          <Route path="/notifications" element={<NotificationPage />} />
          <Route path="/token-usage" element={<TokenUsagePage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Layout>
      <NotificationToast />
    </HashRouter>
  );
}
