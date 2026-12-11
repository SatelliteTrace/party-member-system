import React, { useEffect, useState } from "react";
import { Plus, MessageSquare, Trash2, Database, Shield, BookOpen, Activity, User, Settings, FileText } from "lucide-react";
import { motion, AnimatePresence } from "motion/react";
import { Session, UserProfile, KnowledgeSource, PoliticalStatus } from "../types";
import Logo from "./Logo";

// 政治面貌颜色映射
const POLITICAL_STATUS_COLORS: Record<PoliticalStatus, string> = {
  "群众": "bg-slate-100 text-slate-500",
  "共青团员": "bg-blue-100 text-blue-600",
  "入党申请人": "bg-cyan-100 text-cyan-600",
  "入党积极分子": "bg-amber-100 text-amber-600",
  "发展对象": "bg-purple-100 text-purple-600",
  "预备党员": "bg-green-100 text-green-600",
  "正式党员": "bg-red-100 text-red-600",
};

interface SidebarProps {
  sessions: Session[];
  activeSessionId: string | null;
  onSelectSession: (id: string) => void;
  onCreateSession: () => void;
  onDeleteSession: (id: string) => void;
  user: UserProfile | null;
  knowledgeSources: KnowledgeSource | null;
  isMobileOpen: boolean;
  onCloseMobile: () => void;
  onLogout?: () => void;
  onOpenSettings?: () => void;
  onOpenProfile?: () => void;
  onOpenUsage?: () => void;
}

export default function Sidebar({
  sessions,
  activeSessionId,
  onSelectSession,
  onCreateSession,
  onDeleteSession,
  user,
  knowledgeSources,
  isMobileOpen,
  onCloseMobile,
  onLogout,
  onOpenSettings,
  onOpenProfile,
  onOpenUsage,
}: SidebarProps) {
  const [hoveredSessionId, setHoveredSessionId] = useState<string | null>(null);

  const sourcesList = knowledgeSources
    ? [
        {
          id: "ima",
          name: "IMA管理会计库",
          type: "IMA",
          active: knowledgeSources.ima?.configured,
        },
        {
          id: "obsidian",
          name: "Obsidian笔记库",
          type: "Obsidian",
          active: knowledgeSources.obsidian?.configured,
        },
        {
          id: "web",
          name: "联网搜索源",
          type: "Web",
          active: (knowledgeSources.web_search?.domains?.length ?? 0) > 0,
        },
      ]
    : [];

  return (
    <>
      {/* Mobile Backdrop Overlay */}
      <AnimatePresence>
        {isMobileOpen && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 0.4 }}
            exit={{ opacity: 0 }}
            onClick={onCloseMobile}
            className="fixed inset-0 bg-black z-30 lg:hidden"
          />
        )}
      </AnimatePresence>

      {/* Sidebar Container */}
      <div
        className={`fixed inset-y-0 left-0 w-72 bg-[#F9FAFB] border-r border-slate-200 flex flex-col z-40 transform transition-transform duration-300 ease-in-out lg:translate-x-0 lg:static lg:h-screen ${
          isMobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        {/* Header Branding */}
        <div className="p-6 border-b border-slate-200/60 bg-white">
          <Logo />
        </div>

        {/* Create Session Button Section */}
        <div className="px-6 py-5">
          <button
            onClick={() => {
              onCreateSession();
              onCloseMobile();
            }}
            className="w-full flex items-center justify-center gap-2.5 px-4 py-3 bg-[#1564c3]/5 hover:bg-[#1564c3]/10 text-[#1564c3] font-semibold rounded-full transition-all duration-200 text-sm group cursor-pointer border border-[#1564c3]/10"
            id="btn-new-chat"
          >
            <Plus className="w-4.5 h-4.5 transition-transform group-hover:rotate-90 text-[#1564c3]" />
            <span>开启新对话</span>
          </button>
        </div>

        {/* Sessions History List */}
        <div className="flex-1 overflow-y-auto px-4 space-y-1">
          <div className="px-3 py-1 text-[11px] font-bold text-slate-400 uppercase tracking-wider flex items-center justify-between mb-2">
            <span>历史会话记录</span>
            <span className="bg-slate-200/50 text-slate-500 px-1.5 py-0.5 rounded-md text-[9px] font-bold">
              {sessions.length}
            </span>
          </div>

          <div className="space-y-1 min-h-[150px]">
            {sessions.length === 0 ? (
              <div className="text-center py-8 text-slate-400 text-xs">
                暂无会话，请点击上方创建
              </div>
            ) : (
              <AnimatePresence initial={false}>
                {sessions.map((session) => {
                  const isActive = session.id === activeSessionId;
                  return (
                    <motion.div
                      key={session.id}
                      initial={{ opacity: 0, x: -10 }}
                      animate={{ opacity: 1, x: 0 }}
                      exit={{ opacity: 0, x: -10 }}
                      transition={{ duration: 0.15 }}
                      onMouseEnter={() => setHoveredSessionId(session.id)}
                      onMouseLeave={() => setHoveredSessionId(null)}
                      className={`relative group rounded-lg transition-all duration-200 ${
                        isActive
                          ? "bg-white border border-slate-200 text-slate-700 shadow-xs"
                          : "text-slate-500 hover:bg-slate-100 hover:text-slate-900"
                      }`}
                    >
                      <button
                        onClick={() => {
                          onSelectSession(session.id);
                          onCloseMobile();
                        }}
                        className="w-full text-left px-3.5 py-2.5 flex items-start gap-2.5 pr-10"
                      >
                        <MessageSquare
                          className={`w-4 h-4 mt-0.5 flex-shrink-0 ${
                            isActive ? "text-[#1564c3]" : "text-slate-400"
                          }`}
                        />
                        <span className="text-sm font-medium truncate leading-snug">
                          {session.title || "无标题对话"}
                        </span>
                      </button>

                      {/* Floating Trash/Delete Icon */}
                      {(hoveredSessionId === session.id || isActive) && (
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            onDeleteSession(session.id);
                          }}
                          className="absolute right-2 top-1/2 -translate-y-1/2 p-1 rounded-md text-slate-400 hover:text-red-500 hover:bg-slate-100 transition-colors duration-150"
                          title="删除会话"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      )}
                    </motion.div>
                  );
                })}
              </AnimatePresence>
            )}
          </div>
        </div>

        {/* Connected Databases & User Section */}
        <div className="border-t border-slate-200 bg-white p-6 space-y-4">
          {/* Database Status Indicators */}
          <div className="space-y-2">
            <div className="text-[11px] font-bold text-slate-400 tracking-wider uppercase flex items-center gap-1.5">
              <Database className="w-3.5 h-3.5 text-[#1564c3]" />
              <span>知识库已连接</span>
            </div>

            <div className="grid grid-cols-2 gap-2 text-xs">
              {sourcesList.map((src) => (
                <div
                  key={src.id}
                  className="flex items-center gap-1.5 p-1.5 bg-[#F9FAFB] border border-slate-100 rounded-lg"
                  title={src.name}
                >
                  <span className="relative flex h-1.5 w-1.5">
                    {src.active ? (
                      <>
                        <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
                        <span className="relative inline-flex rounded-full h-1.5 w-1.5 bg-emerald-500"></span>
                      </>
                    ) : (
                      <span className="relative inline-flex rounded-full h-1.5 w-1.5 bg-slate-300"></span>
                    )}
                  </span>
                  <span className="text-[9px] text-slate-500 font-bold uppercase tracking-wider truncate">
                    {src.type}
                  </span>
                  <span className={`text-[9px] font-semibold ml-auto ${src.active ? "text-emerald-600" : "text-slate-400"}`}>
                    {src.active ? "LIVE" : "OFF"}
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* Current User Info - 点击头像打开设置 */}
          {user && (
            <div className="flex flex-col gap-2 bg-white p-2.5 rounded-xl border border-slate-100 shadow-xs">
              <button
                onClick={() => onOpenSettings?.()}
                className="flex items-center gap-3 group cursor-pointer text-left hover:bg-slate-50 rounded-lg p-1 -m-1 transition-colors"
                title="点击修改头像、用户名、密码、API Key"
              >
                <div className="relative flex-shrink-0">
                  <img
                    src={user.avatar ? `${user.avatar}${user.avatar.includes('?') ? '&' : '?'}t=${Date.now()}` : `https://api.dicebear.com/7.x/adventurer/svg?seed=${user.username}`}
                    alt={user.display_name || user.name || user.username}
                    className="w-8 h-8 rounded-full object-cover border border-slate-100"
                    referrerPolicy="no-referrer"
                  />
                  <div className="absolute -bottom-0.5 -right-0.5 w-4 h-4 bg-[#1564c3] rounded-full flex items-center justify-center border-2 border-white">
                    <Settings className="w-2 h-2 text-white" />
                  </div>
                </div>
                <div className="flex flex-col min-w-0 flex-1">
                  <span className="text-xs font-bold text-slate-800 truncate leading-none group-hover:text-[#1564c3] transition-colors">
                    {user.display_name || user.name || user.username}
                  </span>
                  <div className="flex items-center gap-1 mt-1">
                    {user.party_member_profile?.political_status && (
                      <span className={`text-[9px] font-bold px-1.5 py-0.5 rounded ${
                        POLITICAL_STATUS_COLORS[user.party_member_profile.political_status] || "bg-slate-100 text-slate-500"
                      }`}>
                        {user.party_member_profile.political_status}
                      </span>
                    )}
                    <span className="text-[10px] text-slate-400 font-medium truncate">
                      {user.party_member_profile?.department || user.school || "点击设置"}
                    </span>
                  </div>
                </div>
              </button>

              {/* 党员档案入口 */}
              {user.role === "admin" && (
                <button onClick={() => onOpenUsage?.()} className="flex items-center gap-2 px-2 py-1.5 text-[10px] font-medium text-emerald-700 bg-emerald-50 hover:bg-emerald-100 rounded-lg transition-colors border border-emerald-100">
                  <Activity className="w-3.5 h-3.5"/><span>DeepSeek Token 用量</span>
                </button>
              )}
              <button
                onClick={() => onOpenProfile?.()}
                className="flex items-center gap-2 px-2 py-1.5 text-[10px] font-medium text-[#1564c3] bg-[#1564c3]/5 hover:bg-[#1564c3]/10 rounded-lg transition-colors border border-[#1564c3]/10"
              >
                <FileText className="w-3.5 h-3.5" />
                <span>我的个人档案</span>
              </button>

              {onLogout && (
                <button
                  onClick={onLogout}
                  className="mt-1 w-full text-center py-1 text-[10px] text-slate-400 hover:text-red-500 font-bold hover:bg-red-50/50 rounded transition-all duration-150 cursor-pointer border border-transparent hover:border-red-100"
                >
                  退出登录
                </button>
              )}
            </div>
          )}
        </div>

      </div>
    </>
  );
}
