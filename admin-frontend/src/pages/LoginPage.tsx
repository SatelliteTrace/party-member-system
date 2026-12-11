import React, { useState } from "react";
import { LogIn, AlertCircle, ClipboardList } from "lucide-react";
import { login } from "../utils/api";

interface LoginPageProps {
  onLoginSuccess: () => void;
}

export default function LoginPage({ onLoginSuccess }: LoginPageProps) {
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
    try {
      await login(studentId.trim(), password);
      onLoginSuccess();
    } catch (err: any) {
      setError(err.message || "登录失败");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 p-6">
      <div className="w-full max-w-sm bg-white border border-slate-200 rounded-2xl p-8 shadow-lg">
        <div className="flex items-center gap-3 mb-8 justify-center">
          <div className="w-10 h-10 rounded-xl bg-[#1564c3] flex items-center justify-center">
            <ClipboardList className="w-5 h-5 text-white" />
          </div>
          <div>
            <h1 className="text-base font-bold text-gray-800">红帆·智学 · 支部管理中心</h1>
            <p className="text-sm text-gray-500">党员档案、支部任务与Token用量</p>
          </div>
        </div>

        <nav aria-label="选择登录身份" className="grid grid-cols-2 gap-1 rounded-xl bg-slate-100 p-1 mb-6 text-sm font-semibold">
          <a href="/" className="rounded-lg text-slate-600 hover:bg-white py-3 text-center">党员登录</a>
          <span aria-current="page" className="rounded-lg bg-white text-[#1564c3] shadow-sm py-3 text-center">管理员登录</span>
        </nav>
        {error && (
          <div className="p-3 rounded-lg text-xs flex gap-2 items-start mb-4 bg-red-50 text-red-700 border border-red-100">
            <AlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-bold text-slate-400 uppercase tracking-wider mb-2">
              管理员账号
            </label>
            <input
              type="text"
              value={studentId}
              onChange={(e) => setStudentId(e.target.value)}
              placeholder="请输入管理员账号..."
              disabled={loading}
              className="w-full px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-1 focus:ring-[#1564c3] focus:border-[#1564c3]"
            />
          </div>
          <div>
            <label className="block text-xs font-bold text-slate-400 uppercase tracking-wider mb-2">
              密码
            </label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="请输入密码..."
              disabled={loading}
              className="w-full px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-1 focus:ring-[#1564c3] focus:border-[#1564c3]"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="w-full flex items-center justify-center gap-2 py-3 bg-[#1564c3] hover:bg-[#0d4a9e] text-white font-semibold rounded-xl shadow-lg transition-all text-sm disabled:opacity-50"
          >
            <LogIn className="w-4 h-4" />
            <span>{loading ? "登录中..." : "登录管理端"}</span>
          </button>
        </form>
      </div>
    </div>
  );
}
