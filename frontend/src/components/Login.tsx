import React, { useState } from "react";
import { LogIn, UserPlus, AlertCircle } from "lucide-react";

interface LoginProps {
  onLoginSuccess: (user: any) => void;
}

export default function Login({ onLoginSuccess }: LoginProps) {
  const [isRegister, setIsRegister] = useState(false);
  const [studentId, setStudentId] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!studentId.trim() || !password.trim()) {
      setError("请输入学号和密码");
      return;
    }

    setError(null);
    setLoading(true);

    const path = isRegister ? "/api/auth/register" : "/api/auth/login";

    try {
      const response = await fetch(path, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ student_id: studentId.trim(), password }),
      });

      if (!response.ok) {
        const errData = await response.json().catch(() => ({ detail: "操作失败" }));
        throw new Error(errData.detail || `HTTP ${response.status}`);
      }

      const data = await response.json();

      if (isRegister) {
        // Automatically switch to login or log in
        setIsRegister(false);
        setError("注册成功！请使用刚注册的学号和密码进行登录。");
        setPassword("");
      } else {
        localStorage.setItem("access_token", data.access_token);

        // Fetch current user details
        const meRes = await fetch("/api/auth/me", {
          headers: {
            "Authorization": `Bearer ${data.access_token}`
          }
        });

        if (meRes.ok) {
          const userProfile = await meRes.json();
          onLoginSuccess(userProfile);
        } else {
          throw new Error("登录成功但无法获取用户信息");
        }
      }
    } catch (err: any) {
      setError(err.message || "请求失败，请稍候重试");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#F9FAFB] p-6 text-slate-900 font-sans relative overflow-hidden">
      {/* Subtle background gradient accent */}
      <div className="absolute inset-0 bg-gradient-to-br from-[#1564c3]/5 via-transparent to-[#b51d1d]/5 pointer-events-none"></div>

      <div className="w-full max-w-md bg-white border border-slate-200 rounded-3xl p-8 shadow-xl relative overflow-hidden">
        {/* CUFE School Badge + Party Building Branding */}
        <div className="flex items-center gap-3 mb-8 justify-center">
          <img
            src="/logo.png"
            alt="中央财经大学校徽"
            className="w-12 h-12 object-contain rounded-xl shadow-sm bg-white p-0.5"
          />
          <div>
            <h1 className="text-base font-bold leading-tight tracking-tight">
              <span className="text-[#1564c3]">会计学院</span>
              <span className="text-[#b51d1d]">红帆·智学</span>
            </h1>
            <p className="text-[11px] text-slate-500 font-medium">党建智能问答系统 · 登录中心</p>
          </div>
        </div>

        <h2 className="text-xl font-bold text-slate-800 text-center mb-6">
          {isRegister ? "创建新账户" : "红帆·智学 · 党员学习空间"}
        </h2>

        <nav aria-label="选择登录身份" className="grid grid-cols-2 gap-1 rounded-xl bg-slate-100 p-1 mb-6 text-sm font-semibold">
          <span aria-current="page" className="rounded-lg bg-white text-[#1564c3] shadow-sm py-3 text-center">党员登录</span>
          <a href="/admin/login" className="rounded-lg text-slate-600 hover:bg-white py-3 text-center">管理员登录</a>
        </nav>

        {error && (
          <div className={`p-3.5 rounded-xl text-xs flex gap-2 items-start mb-5 ${
            error.includes("成功") ? "bg-emerald-50 text-emerald-800 border border-emerald-100" : "bg-red-50 text-red-800 border border-red-100"
          }`}>
            <AlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-bold text-slate-400 uppercase tracking-wider mb-2">学号 (Student ID)</label>
            <input
              type="text"
              value={studentId}
              onChange={(e) => setStudentId(e.target.value)}
              placeholder="请输入您的学号..."
              disabled={loading}
              className="w-full px-4 py-3 bg-[#F9FAFB] border border-slate-200 rounded-xl text-sm focus:outline-hidden focus:ring-1 focus:ring-[#1564c3] focus:border-[#1564c3] transition-all"
            />
          </div>

          <div>
            <label className="block text-xs font-bold text-slate-400 uppercase tracking-wider mb-2">密码 (Password)</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="请输入密码..."
              disabled={loading}
              className="w-full px-4 py-3 bg-[#F9FAFB] border border-slate-200 rounded-xl text-sm focus:outline-hidden focus:ring-1 focus:ring-[#1564c3] focus:border-[#1564c3] transition-all"
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full flex items-center justify-center gap-2 py-3 bg-[#1564c3] hover:bg-[#0d4a9e] text-white font-semibold rounded-xl shadow-lg hover:shadow-[#1564c3]/20 transition-all duration-150 cursor-pointer text-sm"
          >
            {isRegister ? <UserPlus className="w-4 h-4" /> : <LogIn className="w-4 h-4" />}
            <span>{loading ? "正在处理中..." : isRegister ? "立即注册" : "进入系统"}</span>
          </button>
        </form>

        <div className="mt-6 text-center text-xs">
          <button
            type="button"
            onClick={() => {
              setIsRegister(!isRegister);
              setError(null);
            }}
            className="text-slate-500 hover:text-[#1564c3] font-semibold transition-colors cursor-pointer"
          >
            {isRegister ? "已有账户？立即登录" : "没有账户？现在使用学号注册一个"}
          </button>
        </div>

        <p className="text-center text-[10px] text-slate-400 mt-8">
          开发：会计学院专硕第一党支部
        </p>
      </div>
    </div>
  );
}
