import React, { useEffect, useState } from "react";
import Sidebar from "./components/Sidebar";
import ChatBox from "./components/ChatBox";
import InputArea from "./components/InputArea";
import Login from "./components/Login";
import UserSettingsModal from "./components/UserSettingsModal";
import ReportReview from "./components/ReportReview";
import PartyMemberProfileModal from "./components/PartyMemberProfileModal";
import TokenUsageModal from "./components/TokenUsageModal";
import Dashboard from "./components/Dashboard";
import TaskList from "./components/TaskList";
import TaskDetail from "./components/TaskDetail";
import WorkflowBoard from "./components/WorkflowBoard";
import { Session, UserProfile, KnowledgeSource, Message, FileAttachment, Source, ChatModel, QuizData, QuizQuestion } from "./types";
import { agentToolLabel, streamAgentMessage } from "./utils/sse";
import { parseQuizIntent } from "./utils/quizIntent";
import { Menu, ClipboardCheck } from "lucide-react";

export default function App() {
  const [sessions, setSessions] = useState<Session[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [activeMessages, setActiveMessages] = useState<Message[]>([]);
  const [user, setUser] = useState<UserProfile | null>(null);
  const [knowledgeSources, setKnowledgeSources] = useState<KnowledgeSource | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);
  const [checkingAuth, setCheckingAuth] = useState(true);
  // 当前流式回答的思考过程（reasoning_content），不入库，只用于展示
  const [reasoningText, setReasoningText] = useState<string>("");
  const [showSettings, setShowSettings] = useState(false);
  const [showReview, setShowReview] = useState(false);
  const [showProfile, setShowProfile] = useState(false);
  const [showUsage, setShowUsage] = useState(false);
  const [chatModel, setChatModel] = useState<ChatModel>("deepseek-v4-flash");
  
  // 工作流管理页面状态
  const [currentView, setCurrentView] = useState<"chat" | "dashboard" | "tasks" | "approvals" | "workflow" | "task-detail">("chat");
  const [selectedTaskId, setSelectedTaskId] = useState<number | null>(null);

  // Helper to fetch standard authorization headers
  const getAuthHeaders = () => {
    const token = localStorage.getItem("access_token");
    return token ? { "Authorization": `Bearer ${token}` } : {};
  };

  // Check login on startup
  useEffect(() => {
    async function checkAuth() {
      const token = localStorage.getItem("access_token");
      if (!token) {
        setCheckingAuth(false);
        return;
      }

      try {
        const res = await fetch("/api/auth/me", {
          headers: { "Authorization": `Bearer ${token}` },
        });

        if (res.ok) {
          const profile = await res.json();
          setUser(profile);
          // Initial data load
          loadWorkspaceData();
        } else {
          localStorage.removeItem("access_token");
        }
      } catch (err) {
        console.error("Auth check failed:", err);
      } finally {
        setCheckingAuth(false);
      }
    }

    checkAuth();
  }, []);

  // Fetch workspace data
  const loadWorkspaceData = async () => {
    try {
      const [sourcesRes, sessionsRes] = await Promise.all([
        fetch("/api/knowledge/sources", { headers: getAuthHeaders() }),
        fetch("/api/chat/sessions", { headers: getAuthHeaders() }),
      ]);

      if (sourcesRes.ok) {
        const sourcesData = await sourcesRes.json();
        setKnowledgeSources(sourcesData);
      }

      if (sessionsRes.ok) {
        const sessionsData = await sessionsRes.json();
        setSessions(sessionsData);
        if (sessionsData.length > 0) {
          setActiveSessionId(sessionsData[0].id);
        }
      }
    } catch (error) {
      console.error("Failed to load full-stack workspace data:", error);
    }
  };

  // Load active messages whenever activeSessionId changes
  // 注意：此 useEffect 仅用于初始加载（登录后 loadWorkspaceData 设置 activeSessionId 时触发）。
  // 用户手动点击历史对话时，由 handleSelectSession 直接加载消息，不依赖此 useEffect。
  useEffect(() => {
    if (activeSessionId) {
      // 立即清空旧消息，避免切换 session 时残留上一会话内容
      setActiveMessages([]);
      async function loadSessionMessages() {
        try {
          const res = await fetch(`/api/chat/sessions/${activeSessionId}/messages`, {
            headers: getAuthHeaders(),
          });
          if (res.ok) {
            const messagesData = await res.json();
            setActiveMessages(messagesData);
          }
        } catch (err) {
          console.error("Failed to load messages for session:", activeSessionId, err);
        }
      }
      loadSessionMessages();
    } else {
      setActiveMessages([]);
    }
  }, [activeSessionId]);

  // Handler: Login success
  const handleLoginSuccess = (profile: UserProfile) => {
    setUser(profile);
    loadWorkspaceData();
  };

  // Handler: Logout
  const handleLogout = () => {
    localStorage.removeItem("access_token");
    setUser(null);
    setSessions([]);
    setActiveSessionId(null);
    setActiveMessages([]);
    setKnowledgeSources(null);
  };

  // Handler: Select a historical session
  // 直接加载消息，不依赖 useEffect 间接触发（修复点击历史对话无法加载的问题）
  const handleSelectSession = async (id: string) => {
    // 立即清空旧消息，避免切换时短暂残留上一会话内容
    setActiveMessages([]);
    setActiveSessionId(id);
    if (isMobileSidebarOpen) {
      setIsMobileSidebarOpen(false);
    }

    // 直接发起 fetch 加载消息（不依赖 useEffect，确保每次点击都能加载）
    try {
      const res = await fetch(`/api/chat/sessions/${id}/messages`, {
        headers: getAuthHeaders(),
      });
      if (res.ok) {
        const messagesData = await res.json();
        setActiveMessages(messagesData);
      } else {
        console.error("加载消息失败:", res.status, res.statusText);
      }
    } catch (err) {
      console.error("Failed to load messages for session:", id, err);
    }
  };

  // Handler: Create new empty session
  const handleCreateSession = async () => {
    try {
      const res = await fetch("/api/chat/sessions", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...getAuthHeaders(),
        },
        body: JSON.stringify({ title: "新对话" }),
      });

      if (res.ok) {
        const newSession = await res.json();
        // 立即清空旧消息，避免切换前残留（双保险：useEffect 也会清空）
        setActiveMessages([]);
        setSessions((prev) => [newSession, ...prev]);
        setActiveSessionId(newSession.id);
      }
    } catch (err) {
      console.error("Error creating session:", err);
    }
  };

  // Handler: Delete a session
  const handleDeleteSession = async (id: string) => {
    try {
      const res = await fetch(`/api/chat/sessions/${id}`, {
        method: "DELETE",
        headers: getAuthHeaders(),
      });

      if (res.ok) {
        setSessions((prev) => prev.filter((s) => s.id !== id));
        if (activeSessionId === id) {
          const remaining = sessions.filter((s) => s.id !== id);
          setActiveSessionId(remaining.length > 0 ? remaining[0].id : null);
        }
      }
    } catch (err) {
      console.error("Error deleting session:", err);
    }
  };

  // Handler: Send a new stream chat message
  const handleSendMessage = async (
    text: string,
    options: { knowledgeEnabled: boolean; searchEnabled: boolean; files: FileAttachment[]; model: ChatModel }
  ) => {
    const quizIntent = parseQuizIntent(text);
    if (quizIntent) {
      await handleQuizGenerate(quizIntent.topic, quizIntent.count, options, text);
      return;
    }

    await handleNormalChat(text, options);
  };

  // 普通对话流（原 handleSendMessage 逻辑）
  const handleNormalChat = async (
    text: string,
    options: { knowledgeEnabled: boolean; searchEnabled: boolean; files: FileAttachment[]; model: ChatModel }
  ) => {
    let currentSessionId = activeSessionId;

    // If there is no active session, create one first automatically
    if (!currentSessionId) {
      try {
        const res = await fetch("/api/chat/sessions", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            ...getAuthHeaders(),
          },
          body: JSON.stringify({ title: text.length > 20 ? text.substring(0, 20) + "..." : text }),
        });
        if (res.ok) {
          const newSession = await res.json();
          setSessions((prev) => [newSession, ...prev]);
          currentSessionId = newSession.id;
          setActiveSessionId(newSession.id);
        } else {
          return;
        }
      } catch (err) {
        console.error("Auto session creation failed:", err);
        return;
      }
    }

    setIsLoading(true);
    setReasoningText(""); // 重置思考过程

    // Create client-side optimistic user message & empty assistant response
    const fileIds = options.files.map((f) => f.id);
    const userMsg: Message = {
      id: Date.now(),
      role: "user",
      content: text,
      meta: { file_ids: fileIds },
      created_at: new Date().toISOString(),
    };

    const aiMsgId = Date.now() + 1;
    const initialAiMsg: Message = {
      id: aiMsgId,
      role: "assistant",
      content: "",
      meta: { sources: [] },
      created_at: new Date().toISOString(),
    };

    // Optimistically push messages to activeMessages
    setActiveMessages((prev) => [...prev, userMsg, initialAiMsg]);

    let fullAiResponse = "";

    // Agent Runtime 会自主选择知识、档案、待办、流程和文件工具。
    await streamAgentMessage(
      currentSessionId,
      {
        message: text,
        file_ids: fileIds,
        model: options.model,
        max_steps: 6,
      },
      {
        onAgentStep: (step) => setReasoningText(`Agent 第 ${step} 步：正在判断下一项行动…`),
        onToolStart: (tool) => setReasoningText(`正在${agentToolLabel(tool)}…`),
        onToolResult: (tool, ok) => setReasoningText(`${agentToolLabel(tool)}${ok ? "完成" : "失败"}，正在核对结果…`),
        onQuiz: (quizData) => {
          setActiveMessages((prev) =>
            prev.map((m) => m.id === aiMsgId ? {
              ...m,
              content: `📝 已为您生成「${quizData.topic}」主题的 ${quizData.count} 道自测题：`,
              meta: {
                ...m.meta,
                sources: (quizData.sources || []).map((s) => ({
                  source: s.source as any,
                  title: s.title,
                  url: s.url,
                })),
                quiz: quizData,
              },
            } : m)
          );
        },
        onToken: (chunk) => {
          fullAiResponse += chunk;
          setActiveMessages((prev) =>
            prev.map((m) => {
              if (m.id === aiMsgId) {
                return {
                  ...m,
                  content: fullAiResponse,
                };
              }
              return m;
            })
          );
        },
        onDone: () => {
          setIsLoading(false);
          setReasoningText(""); // 清空思考过程
          // Sync sessions with the database to fetch updated server session titles/lists
          fetch("/api/chat/sessions", { headers: getAuthHeaders() })
            .then((r) => r.json())
            .then((data) => setSessions(data))
            .catch((e) => console.error("Error syncing sessions:", e));
        },
        onError: (err) => {
          setIsLoading(false);
          setReasoningText("");
          setActiveMessages((prev) =>
            prev.map((m) => {
              if (m.id === aiMsgId) {
                return {
                  ...m,
                  content:
                    fullAiResponse +
                    `\n\n⚠️ **流式连接异常**: ${
                      err.message || "请求服务器时发生未知错误"
                    }`,
                };
              }
              return m;
            })
          );
        },
      }
    );
  };

  const handleSuggestedPromptSelect = (prompt: string) => {
    handleSendMessage(prompt, {
      knowledgeEnabled: true,
      searchEnabled: false,
      files: [],
      model: chatModel,
    });
  };

  // ===== 自测题生成处理 =====
  const handleQuizGenerate = async (
    topic: string,
    count: number,
    options: { knowledgeEnabled: boolean; searchEnabled: boolean; files: FileAttachment[]; model: ChatModel },
    userInputText: string
  ) => {
    let currentSessionId = activeSessionId;

    // 确保有会话
    if (!currentSessionId) {
      try {
        const res = await fetch("/api/chat/sessions", {
          method: "POST",
          headers: { "Content-Type": "application/json", ...getAuthHeaders() },
          body: JSON.stringify({ title: `自测题 · ${topic}` }),
        });
        if (res.ok) {
          const newSession = await res.json();
          setSessions((prev) => [newSession, ...prev]);
          currentSessionId = newSession.id;
          setActiveSessionId(newSession.id);
        } else {
          return;
        }
      } catch (err) {
        console.error("Auto session creation failed:", err);
        return;
      }
    }

    setIsLoading(true);

    // 用户消息
    const userMsg: Message = {
      id: Date.now(),
      role: "user",
      content: userInputText,
      meta: { file_ids: [] },
      created_at: new Date().toISOString(),
    };

    // AI 占位消息（生成中）
    const aiMsgId = Date.now() + 1;
    const initialAiMsg: Message = {
      id: aiMsgId,
      role: "assistant",
      content: `📝 正在为您生成「${topic}」主题的 ${count} 道自测题，基于知识库与网页搜索出题中...`,
      meta: { sources: [], quiz: { topic, count: 0, questions: [], sources: [] } },
      created_at: new Date().toISOString(),
    };

    setActiveMessages((prev) => [...prev, userMsg, initialAiMsg]);

    try {
      // 调用 quiz 生成接口
      const res = await fetch("/api/quiz/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json", ...getAuthHeaders() },
        body: JSON.stringify({
          topic,
          count,
          use_knowledge: options.knowledgeEnabled,
          use_web: options.searchEnabled,
          model: options.model,
        }),
      });

      if (!res.ok) {
        throw new Error(`生成失败: ${res.status}`);
      }

      const quizData: QuizData = await res.json();

      // 更新 AI 消息：用 quiz 数据替换占位内容
      setActiveMessages((prev) =>
        prev.map((m) => {
          if (m.id === aiMsgId) {
            return {
              ...m,
              content: quizData.error
                ? `⚠️ 自测题生成失败：${quizData.error}`
                : `📝 已为您生成「${topic}」主题的 ${quizData.count} 道自测题，请开始答题：`,
              meta: {
                sources: (quizData.sources || []).map((s) => ({
                  source: s.source as any,
                  title: s.title,
                  url: s.url,
                })),
                quiz: quizData,
              },
            };
          }
          return m;
        })
      );

      // 同步会话列表（更新标题）
      fetch("/api/chat/sessions", { headers: getAuthHeaders() })
        .then((r) => r.json())
        .then((data) => setSessions(data))
        .catch((e) => console.error("Error syncing sessions:", e));
    } catch (err: any) {
      console.error("Quiz generation failed:", err);
      setActiveMessages((prev) =>
        prev.map((m) => {
          if (m.id === aiMsgId) {
            return {
              ...m,
              content: `⚠️ **自测题生成失败**：${err.message || "请稍后重试"}`,
              meta: { sources: [], quiz: { topic, count: 0, questions: [], sources: [], error: err.message } },
            };
          }
          return m;
        })
      );
    } finally {
      setIsLoading(false);
    }
  };

  // ===== 生成答题报告（传给 QuizPanel） =====
  const handleGenerateQuizReport = async (
    topic: string,
    questions: QuizQuestion[],
    userAnswers: { question_id: number; user_answer: string; is_correct: boolean }[]
  ): Promise<string> => {
    const res = await fetch("/api/quiz/report", {
      method: "POST",
      headers: { "Content-Type": "application/json", ...getAuthHeaders() },
      body: JSON.stringify({ topic, questions, user_answers: userAnswers }),
    });
    if (!res.ok) throw new Error("报告生成失败");
    const data = await res.json();
    return data.report;
  };

  // Handler: user profile updated from settings modal
  const handleUserUpdate = (updated: UserProfile) => {
    setUser(updated);
  };

  if (checkingAuth) {
    return (
      <div className="flex h-screen items-center justify-center bg-slate-50 text-slate-500 font-sans text-sm font-semibold">
        <div className="flex flex-col items-center gap-3">
          <div className="w-8 h-8 border-4 border-[#1564c3] border-t-transparent rounded-full animate-spin"></div>
          <span>正在进入党建智能问答系统...</span>
        </div>
      </div>
    );
  }

  // Redirect to login screen if unauthorized
  if (!user) {
    return <Login onLoginSuccess={handleLoginSuccess} />;
  }

  const activeSession = sessions.find((s) => s.id === activeSessionId) || null;

  return (
    <div className="flex h-screen bg-slate-100 overflow-hidden" id="app-container">
      {/* Sidebar - Desktop drawer & Mobile slides */}
      <Sidebar
        sessions={sessions}
        activeSessionId={activeSessionId}
        onSelectSession={handleSelectSession}
        onCreateSession={handleCreateSession}
        onDeleteSession={handleDeleteSession}
        user={user}
        knowledgeSources={knowledgeSources}
        isMobileOpen={isMobileSidebarOpen}
        onCloseMobile={() => setIsMobileSidebarOpen(false)}
        onLogout={handleLogout}
        onOpenSettings={() => setShowSettings(true)}
        onOpenProfile={() => setShowProfile(true)}
        onOpenUsage={() => setShowUsage(true)}
      />

      {/* Main Container Content */}
      <div className="flex-1 flex flex-col min-w-0 relative h-full">
        {/* Mobile Header Bar */}
        <div className="lg:hidden h-14 border-b border-gray-200 bg-white px-4 flex items-center justify-between z-20">
          <button
            onClick={() => setIsMobileSidebarOpen(true)}
            className="p-2 rounded-lg hover:bg-slate-100 text-gray-600"
            id="btn-mobile-menu"
          >
            <Menu className="w-5 h-5" />
          </button>
          <div className="flex items-center gap-1">
            <span className="text-xs font-bold text-[#1564c3] uppercase tracking-widest bg-[#1564c3]/10 px-2 py-0.5 rounded border border-[#1564c3]/20">
              会扬·红帆党建问答
            </span>
          </div>
          <button
            onClick={() => setShowReview(true)}
            className="p-2 rounded-lg hover:bg-slate-100 text-[#1564c3]"
            title="思想汇报审核"
          >
            <ClipboardCheck className="w-5 h-5" />
          </button>
        </div>

        {/* Chat Stream View */}
        <ChatBox
          activeSessionTitle={activeSession ? activeSession.title : ""}
          messages={activeMessages}
          isLoading={isLoading}
          onSelectSuggestedPrompt={handleSuggestedPromptSelect}
          model={chatModel}
          reasoningText={reasoningText}
          onGenerateQuizReport={handleGenerateQuizReport}
        />

        {/* Floating Input Area */}
        <div className="relative">
          <InputArea
            onSendMessage={handleSendMessage}
            isLoading={isLoading}
            model={chatModel}
            onModelChange={setChatModel}
          />
          {/* 审核按钮：固定在对话框右侧（页面右下角），避免与其他图标重合 */}
          <button
            onClick={() => setShowReview(true)}
            className="hidden lg:flex absolute right-0 -top-16 z-30 flex-col items-center justify-center gap-1 px-3 py-2.5 text-xs font-medium text-[#1564c3] bg-white hover:bg-[#1564c3]/5 rounded-xl border border-[#1564c3]/20 transition-all shadow-lg w-20"
            title="思想汇报审核"
          >
            <ClipboardCheck className="w-5 h-5" />
            <span className="text-[10px] leading-tight text-center">思想汇报<br/>审核</span>
          </button>
        </div>
      </div>

      {/* User Settings Modal */}
      {showSettings && user && (
        <UserSettingsModal
          user={user}
          onClose={() => setShowSettings(false)}
          onUpdateSuccess={handleUserUpdate}
        />
      )}

      {/* Report Review Modal */}
      {showReview && (
        <ReportReview onClose={() => setShowReview(false)} />
      )}

      {/* Party Member Profile Modal */}
      {showProfile && user && (
        <PartyMemberProfileModal
          user={user}
          onClose={() => setShowProfile(false)}
          onUpdateSuccess={(profile) => {
            setUser((prev) => prev ? { ...prev, party_member_profile: profile } : prev);
          }}
        />
      )}
      {showUsage && <TokenUsageModal onClose={() => setShowUsage(false)} />}
    </div>
  );
}
