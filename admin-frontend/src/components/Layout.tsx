import React, { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { motion, AnimatePresence } from "motion/react";
import {
  LayoutDashboard, CheckSquare, Users, Bell, ClipboardList,
  ChevronRight, ExternalLink, LogOut, UserCog, Activity
} from "lucide-react";
import { useWorkflowStore } from "../store/useWorkflowStore";

const NAV_ITEMS = [
  { path: "/", label: "工作台", icon: LayoutDashboard },
  { path: "/tasks", label: "待办任务", icon: CheckSquare },
  { path: "/members", label: "党员名册", icon: Users },
  { path: "/party-members", label: "党员档案管理", icon: UserCog },
  { path: "/token-usage", label: "Token用量监测", icon: Activity },
  { path: "/notifications", label: "通知中心", icon: Bell },
];

interface LayoutProps {
  onLogout: () => void;
  children: React.ReactNode;
}

export default function Layout({ onLogout, children }: LayoutProps) {
  const location = useLocation();
  const { tasks, notifications, refresh } = useWorkflowStore();

  useEffect(() => { void refresh(); }, [refresh]);

  const pendingCount = tasks.filter((t) => t.status === "PENDING").length;
  const approvalCount = tasks.filter((t) => t.status === "SUBMITTED").length;
  const overdueCount = tasks.filter((t) => t.status === "OVERDUE").length;
  const unreadCount = notifications.filter((n) => !n.is_read).length;

  const navBadges: Record<string, number> = {
    "/tasks": pendingCount + approvalCount,
    "/notifications": unreadCount,
  };

  return (
    <div className="flex h-screen bg-slate-50 overflow-hidden">
      {/* 侧边栏 */}
      <aside className="w-60 bg-white border-r border-slate-200 flex flex-col flex-shrink-0">
        {/* Logo 区 */}
        <div className="px-5 py-5 border-b border-slate-100">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-[#1564c3] flex items-center justify-center shadow-sm">
              <ClipboardList className="w-5 h-5 text-white" />
            </div>
            <div>
              <h1 className="text-sm font-bold text-gray-800 leading-tight">红帆·智学管理中心</h1>
              <p className="text-[10px] text-gray-400 mt-0.5">管理端 · 已接入数据库</p>
            </div>
          </div>
        </div>

        {/* 导航 */}
        <nav className="flex-1 px-3 py-4 space-y-1">
          {NAV_ITEMS.map((item) => {
            const isActive = location.pathname === item.path ||
              (item.path !== "/" && location.pathname.startsWith(item.path));
            const badge = navBadges[item.path];
            const Icon = item.icon;
            return (
              <Link
                key={item.path}
                to={item.path}
                className={`flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all ${
                  isActive
                    ? "bg-[#1564c3]/8 text-[#1564c3]"
                    : "text-gray-600 hover:bg-slate-50 hover:text-gray-900"
                }`}
              >
                <Icon className={`w-4 h-4 ${isActive ? "text-[#1564c3]" : "text-gray-400"}`} />
                <span className="flex-1">{item.label}</span>
                {badge > 0 && (
                  <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded-full ${
                    isActive ? "bg-[#1564c3] text-white" : "bg-red-500 text-white"
                  }`}>
                    {badge}
                  </span>
                )}
              </Link>
            );
          })}
        </nav>

        {/* 底部操作区 */}
        <div className="px-3 py-4 border-t border-slate-100 space-y-2">
          {/* 跳转问答系统 */}
          <a
            href="/"
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center gap-2 px-3 py-2 text-xs text-gray-500 hover:text-[#1564c3] hover:bg-slate-50 rounded-lg transition-colors"
          >
            <ExternalLink className="w-3.5 h-3.5" />
            <span>打开党建问答系统</span>
          </a>

          {/* 登出 */}
          <button
            onClick={onLogout}
            className="w-full flex items-center gap-2 px-3 py-2 text-xs text-gray-400 hover:text-red-600 hover:bg-red-50 rounded-lg transition-colors"
          >
            <LogOut className="w-3.5 h-3.5" />
            <span>退出管理端</span>
          </button>
        </div>
      </aside>

      {/* 主内容区 */}
      <main className="flex-1 flex flex-col overflow-hidden">
        {/* 顶栏 */}
        <header className="h-14 bg-white border-b border-slate-200 px-6 flex items-center justify-between flex-shrink-0">
          <div className="flex items-center gap-2 text-sm text-gray-500">
            <span>会计学院党委</span>
            <ChevronRight className="w-3.5 h-3.5 text-gray-300" />
            <span className="font-semibold text-gray-800">
              {NAV_ITEMS.find((n) =>
                n.path === "/" ? location.pathname === "/" : location.pathname.startsWith(n.path)
              )?.label || "支部工作管理台账系统"}
            </span>
          </div>

          {/* 逾期预警 */}
          {overdueCount > 0 && (
            <div className="flex items-center gap-2 px-3 py-1 bg-red-50 border border-red-200 rounded-lg">
              <span className="w-2 h-2 rounded-full bg-red-500 animate-pulse" />
              <span className="text-xs font-semibold text-red-600">
                {overdueCount} 项材料逾期
              </span>
            </div>
          )}
        </header>

        {/* 页面内容 */}
        <div className="flex-1 overflow-y-auto">
          {children}
        </div>
      </main>
    </div>
  );
}
