import React, { useEffect, useRef, useState } from "react";
import { X, Camera, KeyRound, Save, Zap, Brain, Check, AlertCircle, Loader2, BookOpen, Search, ExternalLink, Trash2, Plus, RefreshCw } from "lucide-react";
import { UserProfile, SystemSettings, DeepSeekPoolStatus } from "../types";

interface ImaBase {
  kb_id: string;
  kb_name: string;
  cover_url?: string;
  content_count?: string;
  base_type?: string;
  role_type?: string;
}

interface UserSettingsModalProps {
  user: UserProfile;
  onClose: () => void;
  onUpdateSuccess: (updated: UserProfile) => void;
}

export default function UserSettingsModal({ user, onClose, onUpdateSuccess }: UserSettingsModalProps) {
  const [displayName, setDisplayName] = useState(user.display_name || "");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [avatarPreview, setAvatarPreview] = useState(user.avatar || "");
  const [isUploadingAvatar, setIsUploadingAvatar] = useState(false);
  const [isSavingProfile, setIsSavingProfile] = useState(false);
  const [profileMsg, setProfileMsg] = useState<{ type: "success" | "error"; text: string } | null>(null);

  // 系统设置
  const [sysSettings, setSysSettings] = useState<SystemSettings | null>(null);
  const [poolStatus, setPoolStatus] = useState<DeepSeekPoolStatus | null>(null);

  // DeepSeek keys
  const [dsKeyName, setDsKeyName] = useState("default");
  const [dsApiKey, setDsApiKey] = useState("");
  const [dsBaseUrl, setDsBaseUrl] = useState("https://api.deepseek.com");
  const [isSavingDs, setIsSavingDs] = useState(false);
  const [dsMsg, setDsMsg] = useState<{ type: "success" | "error"; text: string } | null>(null);

  // IMA 配置
  const [imaClientId, setImaClientId] = useState("");
  const [imaApiKey, setImaApiKey] = useState("");
  const [imaKbId, setImaKbId] = useState("");
  const [imaBases, setImaBases] = useState<ImaBase[]>([]);
  const [isLoadingBases, setIsLoadingBases] = useState(false);
  const [isSavingIma, setIsSavingIma] = useState(false);
  const [imaMsg, setImaMsg] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [imaTestQuery, setImaTestQuery] = useState("");
  const [imaTestResult, setImaTestResult] = useState<any[] | null>(null);
  const [isTestingIma, setIsTestingIma] = useState(false);

  // Obsidian 配置
  const [obsidianPath, setObsidianPath] = useState("");
  const [obsidianConfigured, setObsidianConfigured] = useState(false);
  const [obsidianNoteCount, setObsidianNoteCount] = useState(0);
  const [isSavingObsidian, setIsSavingObsidian] = useState(false);
  const [obsidianMsg, setObsidianMsg] = useState<{ type: "success" | "error"; text: string } | null>(null);

  // 知识库来源开关
  const [imaEnabled, setImaEnabled] = useState(true);
  const [obsidianEnabled, setObsidianEnabled] = useState(true);

  const fileInputRef = useRef<HTMLInputElement>(null);

  const getAuthHeaders = () => {
    const token = localStorage.getItem("access_token");
    return token ? { Authorization: `Bearer ${token}` } : {};
  };

  // 加载系统设置（DeepSeek keys + IMA 配置 + Obsidian 配置）
  const loadSettings = async () => {
    try {
      const res = await fetch("/api/settings", { headers: getAuthHeaders() });
      if (res.ok) {
        const data: SystemSettings = await res.json();
        setSysSettings(data);
        // 回填 IMA 配置
        if (data.ima) {
          setImaClientId(data.ima.client_id || "");
          setImaKbId(data.ima.kb_id || "");
        }
        // 回填 Obsidian 配置
        if (data.obsidian) {
          setObsidianPath(data.obsidian.vault_path || "");
          setObsidianNoteCount(data.obsidian.note_count || 0);
          setObsidianConfigured(data.obsidian.configured || false);
        }
        // 回填知识库来源开关
        if (data.knowledge_sources) {
          setImaEnabled(data.knowledge_sources.ima_enabled ?? true);
          setObsidianEnabled(data.knowledge_sources.obsidian_enabled ?? true);
        }
        if (user.role === "admin") {
          const poolRes = await fetch("/api/settings/deepseek-pool-status", { headers: getAuthHeaders() });
          if (poolRes.ok) setPoolStatus(await poolRes.json());
        }
      }
    } catch (e) {
      console.error("加载设置失败", e);
    }
  };

  useEffect(() => {
    loadSettings();
  }, []);

  // ===== 头像上传 =====
  const handleAvatarUpload = async (file: File) => {
    setIsUploadingAvatar(true);
    const formData = new FormData();
    formData.append("file", file);
    try {
      const res = await fetch("/api/upload/avatar", {
        method: "POST",
        headers: getAuthHeaders(),
        body: formData,
      });
      if (!res.ok) throw new Error("头像上传失败");
      const data = await res.json();
      // 头像路径加时间戳防缓存
      const avatarUrl = `/uploads/avatars/${data.original_name}`;
      // 后端已更新 user.avatar，这里需要拿到实际存的文件名
      // 后端用 user_id_timestamp.ext 命名，但返回的 original_name 是原始文件名
      // 重新拉取用户信息获取正确 avatar 路径
      const meRes = await fetch("/api/auth/me", { headers: getAuthHeaders() });
      if (meRes.ok) {
        const me = await meRes.json();
        if (me.avatar) {
          setAvatarPreview(`${me.avatar}?t=${Date.now()}`);
          onUpdateSuccess({ ...user, ...me });
        }
      }
    } catch (err) {
      setProfileMsg({ type: "error", text: "头像上传失败" });
    } finally {
      setIsUploadingAvatar(false);
    }
  };

  // ===== 保存个人资料 =====
  const handleSaveProfile = async () => {
    if (password && password !== confirmPassword) {
      setProfileMsg({ type: "error", text: "两次输入的密码不一致" });
      return;
    }
    setIsSavingProfile(true);
    setProfileMsg(null);
    try {
      const body: Record<string, unknown> = {
        display_name: displayName,
        avatar: avatarPreview.split("?")[0],
      };
      if (password) body.password = password;

      const res = await fetch(`/api/users/${user.id}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json", ...getAuthHeaders() },
        body: JSON.stringify(body),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: "保存失败" }));
        throw new Error(err.detail);
      }
      const updated = await res.json();
      setProfileMsg({ type: "success", text: "资料已保存" });
      setPassword("");
      setConfirmPassword("");
      onUpdateSuccess({ ...user, ...updated });
    } catch (err: any) {
      setProfileMsg({ type: "error", text: err.message || "保存失败" });
    } finally {
      setIsSavingProfile(false);
    }
  };

  // ===== DeepSeek: 新增 key =====
  const handleAddDsKey = async () => {
    if (!dsApiKey.trim()) {
      setDsMsg({ type: "error", text: "请输入 API Key" });
      return;
    }
    setIsSavingDs(true);
    setDsMsg(null);
    try {
      const res = await fetch("/api/settings/deepseek-key", {
        method: "POST",
        headers: { "Content-Type": "application/json", ...getAuthHeaders() },
        body: JSON.stringify({ api_key: dsApiKey, base_url: dsBaseUrl, key_name: dsKeyName }),
      });
      if (!res.ok) throw new Error("保存失败");
      setDsMsg({ type: "success", text: "API Key 已添加" });
      setDsApiKey("");
      setDsKeyName("default");
      await loadSettings();
    } catch (err: any) {
      setDsMsg({ type: "error", text: err.message || "保存失败" });
    } finally {
      setIsSavingDs(false);
    }
  };

  // ===== DeepSeek: 删除 key =====
  const handleDeleteDsKey = async (id: number) => {
    if (!confirm("确定删除这条 API Key？")) return;
    try {
      await fetch(`/api/settings/deepseek-key/${id}`, {
        method: "DELETE",
        headers: getAuthHeaders(),
      });
      await loadSettings();
    } catch (e) {
      console.error("删除失败", e);
    }
  };

  const handleToggleDsKey = async (id: number, isActive: boolean) => {
    try {
      const res = await fetch(`/api/settings/deepseek-key/${id}/active`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json", ...getAuthHeaders() },
        body: JSON.stringify({ is_active: !isActive }),
      });
      if (!res.ok) throw new Error("更新状态失败");
      await loadSettings();
    } catch (err: any) {
      setDsMsg({ type: "error", text: err.message || "更新状态失败" });
    }
  };

  // ===== IMA: 保存配置 =====
  const handleSaveIma = async () => {
    setIsSavingIma(true);
    setImaMsg(null);
    try {
      const res = await fetch("/api/settings/ima-config", {
        method: "PUT",
        headers: { "Content-Type": "application/json", ...getAuthHeaders() },
        body: JSON.stringify({ client_id: imaClientId, api_key: imaApiKey, kb_id: imaKbId }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || "保存失败");
      }
      setImaMsg({ type: "success", text: "IMA 配置已保存" });
      await loadSettings();
    } catch (e: any) {
      setImaMsg({ type: "error", text: e.message });
    } finally {
      setIsSavingIma(false);
    }
  };

  // ===== IMA: 列出知识库 =====
  const handleListBases = async () => {
    // 先保存配置（如果输入框有值），再列出
    if (imaClientId && imaApiKey) {
      await fetch("/api/settings/ima-config", {
        method: "PUT",
        headers: { "Content-Type": "application/json", ...getAuthHeaders() },
        body: JSON.stringify({ client_id: imaClientId, api_key: imaApiKey, kb_id: imaKbId }),
      });
    }
    setIsLoadingBases(true);
    setImaBases([]);
    try {
      const res = await fetch("/api/knowledge/ima/bases", { headers: getAuthHeaders() });
      if (res.ok) {
        const data = await res.json();
        setImaBases(data.bases || []);
      } else {
        const err = await res.json().catch(() => ({}));
        setImaMsg({ type: "error", text: err.detail || "获取知识库列表失败" });
      }
    } catch (e) {
      setImaMsg({ type: "error", text: "网络错误" });
    } finally {
      setIsLoadingBases(false);
    }
  };

  // ===== IMA: 测试搜索 =====
  const handleTestSearch = async () => {
    if (!imaTestQuery.trim()) return;
    setIsTestingIma(true);
    setImaTestResult(null);
    try {
      const res = await fetch("/api/knowledge/ima/test-search", {
        method: "POST",
        headers: { "Content-Type": "application/json", ...getAuthHeaders() },
        body: JSON.stringify({ query: imaTestQuery, kb_id: imaKbId }),
      });
      const data = await res.json();
      if (res.ok) {
        setImaTestResult(data.results || []);
      } else {
        setImaMsg({ type: "error", text: data.detail || "测试失败" });
      }
    } catch (e) {
      setImaMsg({ type: "error", text: "网络错误" });
    } finally {
      setIsTestingIma(false);
    }
  };

  // ===== Obsidian: 保存配置 =====
  const handleSaveObsidian = async () => {
    setIsSavingObsidian(true);
    setObsidianMsg(null);
    try {
      const res = await fetch("/api/settings/obsidian-config", {
        method: "PUT",
        headers: { "Content-Type": "application/json", ...getAuthHeaders() },
        body: JSON.stringify({ vault_path: obsidianPath }),
      });
      if (res.ok) {
        const data = await res.json();
        setObsidianConfigured(data.configured);
        setObsidianNoteCount(data.note_count || 0);
        setObsidianMsg({ type: "success", text: `Obsidian 知识库已${data.configured ? "连接" : "配置"}（${data.note_count || 0} 篇笔记）` });
      } else {
        const data = await res.json().catch(() => ({}));
        setObsidianMsg({ type: "error", text: data.detail || "保存失败" });
      }
    } catch (e) {
      setObsidianMsg({ type: "error", text: "网络错误" });
    } finally {
      setIsSavingObsidian(false);
    }
  };

  // ===== Obsidian: 重新加载 =====
  const handleReloadObsidian = async () => {
    setObsidianMsg(null);
    try {
      const res = await fetch("/api/settings/obsidian-reload", {
        method: "POST",
        headers: getAuthHeaders(),
      });
      if (res.ok) {
        const data = await res.json();
        setObsidianNoteCount(data.note_count || 0);
        setObsidianConfigured(data.configured);
        setObsidianMsg({ type: "success", text: `已重新加载（${data.note_count || 0} 篇笔记）` });
      }
    } catch (e) {
      setObsidianMsg({ type: "error", text: "重载失败" });
    }
  };

  // ===== 知识库来源开关切换 =====
  const handleToggleKnowledgeSource = async (source: "ima" | "obsidian", enabled: boolean) => {
    try {
      await fetch("/api/settings/knowledge-source-toggle", {
        method: "PUT",
        headers: { "Content-Type": "application/json", ...getAuthHeaders() },
        body: JSON.stringify({ source, is_enabled: enabled }),
      });
      if (source === "ima") setImaEnabled(enabled);
      if (source === "obsidian") setObsidianEnabled(enabled);
    } catch (e) {
      console.error("切换知识库来源失败", e);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={onClose}
    >
      <div
        className="w-full max-w-lg max-h-[90vh] overflow-y-auto bg-white rounded-3xl shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="sticky top-0 bg-white border-b border-slate-100 px-6 py-4 flex items-center justify-between z-10 rounded-t-3xl">
          <h2 className="text-lg font-bold text-slate-800">用户设置</h2>
          <button onClick={onClose} className="p-1.5 rounded-lg hover:bg-slate-100 text-slate-400">
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="p-6 space-y-6">
          {/* ===== 头像区 ===== */}
          <section>
            <h3 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-3">头像</h3>
            <div className="flex items-center gap-4">
              <div className="relative group">
                <div className="w-20 h-20 rounded-full overflow-hidden bg-slate-100 border-2 border-slate-200">
                  {avatarPreview ? (
                    <img src={avatarPreview} alt="头像" className="w-full h-full object-cover" />
                  ) : (
                    <div className="w-full h-full flex items-center justify-center text-2xl font-bold text-slate-300">
                      {(user.student_id || "U")[0].toUpperCase()}
                    </div>
                  )}
                </div>
                <button
                  onClick={() => fileInputRef.current?.click()}
                  disabled={isUploadingAvatar}
                  className="absolute -bottom-1 -right-1 w-8 h-8 bg-[#1564c3] text-white rounded-full flex items-center justify-center shadow-lg hover:bg-[#0d4a9e] transition-colors disabled:opacity-50"
                  title="更换头像"
                >
                  {isUploadingAvatar ? <Loader2 className="w-4 h-4 animate-spin" /> : <Camera className="w-4 h-4" />}
                </button>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/png,image/jpeg,image/gif,image/webp"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) handleAvatarUpload(f);
                  }}
                />
              </div>
              <div className="text-xs text-slate-400 leading-relaxed">
                点击相机图标上传新头像<br />
                支持 PNG / JPG / GIF / WebP，最大 5MB
              </div>
            </div>
          </section>

          {/* ===== 账号信息 ===== */}
          <section>
            <h3 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-3">账号信息</h3>
            <div className="space-y-3">
              <div>
                <label className="block text-xs font-semibold text-slate-500 mb-1.5">学号（唯一编码，不可修改）</label>
                <input
                  type="text"
                  value={user.student_id}
                  disabled
                  className="w-full px-3 py-2.5 bg-slate-100 border border-slate-200 rounded-xl text-sm text-slate-500 cursor-not-allowed"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-500 mb-1.5">显示名（可选）</label>
                <input
                  type="text"
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                  placeholder="如：张三 / 党员"
                  className="w-full px-3 py-2.5 bg-[#F9FAFB] border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-1 focus:ring-[#1564c3] focus:border-[#1564c3]"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-500 mb-1.5">新密码</label>
                  <input
                    type="password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="留空则不修改"
                    className="w-full px-3 py-2.5 bg-[#F9FAFB] border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-1 focus:ring-[#1564c3] focus:border-[#1564c3]"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-500 mb-1.5">确认密码</label>
                  <input
                    type="password"
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    placeholder="再次输入"
                    className="w-full px-3 py-2.5 bg-[#F9FAFB] border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-1 focus:ring-[#1564c3] focus:border-[#1564c3]"
                  />
                </div>
              </div>
            </div>

            {profileMsg && (
              <div className={`mt-3 p-2.5 rounded-lg text-xs flex items-center gap-2 ${
                profileMsg.type === "success" ? "bg-emerald-50 text-emerald-700 border border-emerald-100" : "bg-red-50 text-red-700 border border-red-100"
              }`}>
                {profileMsg.type === "success" ? <Check className="w-4 h-4" /> : <AlertCircle className="w-4 h-4" />}
                <span>{profileMsg.text}</span>
              </div>
            )}

            <button
              onClick={handleSaveProfile}
              disabled={isSavingProfile}
              className="mt-3 w-full flex items-center justify-center gap-2 py-2.5 bg-[#1564c3] hover:bg-[#0d4a9e] text-white font-semibold rounded-xl text-sm transition-colors disabled:opacity-50"
            >
              {isSavingProfile ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
              保存资料
            </button>
          </section>

          {user.role === "admin" && (<>
          {/* ===== DeepSeek API Keys（多条，全局公用） ===== */}
          <section>
            <h3 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-3 flex items-center gap-1.5">
              <KeyRound className="w-3.5 h-3.5" />
              DeepSeek API Keys
              <span className="ml-auto text-[10px] text-slate-400 normal-case font-medium">{sysSettings?.deepseek_keys.length || 0} 条已保存</span>
            </h3>

            {poolStatus && (
              <div className="mb-3 px-3 py-2 rounded-lg bg-blue-50 border border-blue-100 text-[10px] text-blue-700">
                密钥池已加载 {poolStatus.configured_keys} 条 · 问答/Agent ≤ {poolStatus.limits.interactive} · 审核 ≤ {poolStatus.limits.review} · 全站 ≤ {poolStatus.limits.total} · 单密钥 ≤ {poolStatus.limits.per_key}
              </div>
            )}

            {/* 已保存的 key 列表 */}
            {sysSettings && sysSettings.deepseek_keys.length > 0 && (
              <div className="mb-3 space-y-1.5 max-h-40 overflow-y-auto">
                {sysSettings.deepseek_keys.map((k) => (
                  <div key={k.id} className="flex items-center gap-2 p-2.5 bg-[#F9FAFB] border border-slate-200 rounded-lg text-xs">
                    <KeyRound className="w-3 h-3 text-slate-400 flex-shrink-0" />
                    <div className="flex-1 min-w-0">
                      <div className="font-bold text-slate-700 truncate">{k.key_name}</div>
                      <div className="text-slate-400 font-mono text-[10px]">{k.api_key_display}</div>
                    </div>
                    <button
                      onClick={() => handleToggleDsKey(k.id, k.is_active)}
                      title={k.is_active ? "点击停用" : "点击启用"}
                      className={`px-1.5 py-0.5 rounded text-[9px] font-bold ${k.is_active ? "bg-emerald-100 text-emerald-700" : "bg-slate-100 text-slate-400"}`}
                    >
                      {k.is_active ? "启用" : "停用"}
                    </button>
                    <button
                      onClick={() => handleDeleteDsKey(k.id)}
                      className="p-1 text-slate-300 hover:text-red-500 transition-colors"
                      title="删除"
                    >
                      <Trash2 className="w-3 h-3" />
                    </button>
                  </div>
                ))}
              </div>
            )}

            {/* 新增 key */}
            <div className="space-y-3">
              <div className="grid grid-cols-3 gap-2">
                <div className="col-span-1">
                  <label className="block text-xs font-semibold text-slate-500 mb-1.5">名称</label>
                  <input
                    type="text"
                    value={dsKeyName}
                    onChange={(e) => setDsKeyName(e.target.value)}
                    placeholder="default"
                    className="w-full px-3 py-2.5 bg-[#F9FAFB] border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-1 focus:ring-[#1564c3]"
                  />
                </div>
                <div className="col-span-2">
                  <label className="block text-xs font-semibold text-slate-500 mb-1.5">Base URL</label>
                  <input
                    type="text"
                    value={dsBaseUrl}
                    onChange={(e) => setDsBaseUrl(e.target.value)}
                    className="w-full px-3 py-2.5 bg-[#F9FAFB] border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-1 focus:ring-[#1564c3] font-mono"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-500 mb-1.5">API Key</label>
                <input
                  type="password"
                  value={dsApiKey}
                  onChange={(e) => setDsApiKey(e.target.value)}
                  placeholder="sk-xxxxxxxxxxxxxxxx"
                  className="w-full px-3 py-2.5 bg-[#F9FAFB] border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-1 focus:ring-[#1564c3] focus:border-[#1564c3] font-mono"
                />
              </div>
            </div>

            {dsMsg && (
              <div className={`mt-3 p-2.5 rounded-lg text-xs flex items-center gap-2 ${
                dsMsg.type === "success" ? "bg-emerald-50 text-emerald-700 border border-emerald-100" : "bg-red-50 text-red-700 border border-red-100"
              }`}>
                {dsMsg.type === "success" ? <Check className="w-4 h-4" /> : <AlertCircle className="w-4 h-4" />}
                <span>{dsMsg.text}</span>
              </div>
            )}

            <button
              onClick={handleAddDsKey}
              disabled={isSavingDs}
              className="mt-3 w-full flex items-center justify-center gap-2 py-2.5 bg-slate-700 hover:bg-slate-800 text-white font-semibold rounded-xl text-sm transition-colors disabled:opacity-50"
            >
              {isSavingDs ? <Loader2 className="w-4 h-4 animate-spin" /> : <Plus className="w-4 h-4" />}
              添加 API Key
            </button>
          </section>

          {/* ===== IMA 知识库配置（全局唯一） ===== */}
          <section>
            <h3 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-3 flex items-center gap-1.5">
              <BookOpen className="w-3.5 h-3.5" />
              IMA 知识库
              <a
                href="https://ima.qq.com/agent-interface"
                target="_blank"
                rel="noopener noreferrer"
                className="ml-auto text-[10px] text-[#1564c3] hover:underline normal-case font-medium flex items-center gap-0.5"
              >
                获取凭证 <ExternalLink className="w-2.5 h-2.5" />
              </a>
            </h3>

            <div className="space-y-3">
              <div>
                <label className="block text-xs font-semibold text-slate-500 mb-1.5">Client ID</label>
                <input
                  type="text"
                  value={imaClientId}
                  onChange={(e) => setImaClientId(e.target.value)}
                  placeholder="在 ima.qq.com/agent-interface 获取"
                  className="w-full px-3 py-2.5 bg-[#F9FAFB] border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-1 focus:ring-[#1564c3] focus:border-[#1564c3] font-mono"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-500 mb-1.5">API Key</label>
                <input
                  type="password"
                  value={imaApiKey}
                  onChange={(e) => setImaApiKey(e.target.value)}
                  placeholder="IMA OpenAPI Key"
                  className="w-full px-3 py-2.5 bg-[#F9FAFB] border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-1 focus:ring-[#1564c3] focus:border-[#1564c3] font-mono"
                />
              </div>

              {/* 知识库 ID 选择 */}
              <div>
                <label className="block text-xs font-semibold text-slate-500 mb-1.5">
                  知识库 ID
                  <button
                    type="button"
                    onClick={handleListBases}
                    disabled={isLoadingBases}
                    className="ml-2 text-[10px] text-[#1564c3] hover:underline font-medium disabled:opacity-50"
                  >
                    {isLoadingBases ? "加载中..." : "列出我的知识库"}
                  </button>
                </label>
                <input
                  type="text"
                  value={imaKbId}
                  onChange={(e) => setImaKbId(e.target.value)}
                  placeholder="知识库 ID（可从下方列表选择）"
                  className="w-full px-3 py-2.5 bg-[#F9FAFB] border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-1 focus:ring-[#1564c3] focus:border-[#1564c3] font-mono"
                />
                {imaBases.length > 0 && (
                  <div className="mt-2 max-h-32 overflow-y-auto border border-slate-200 rounded-lg divide-y divide-slate-100">
                    {imaBases.map((b) => (
                      <button
                        key={b.kb_id}
                        type="button"
                        onClick={() => setImaKbId(b.kb_id)}
                        className={`w-full text-left px-3 py-2 text-xs hover:bg-slate-50 transition-colors flex items-center gap-2 ${
                          imaKbId === b.kb_id ? "bg-[#1564c3]/5 text-[#1564c3] font-bold" : "text-slate-600"
                        }`}
                      >
                        <BookOpen className="w-3 h-3 flex-shrink-0" />
                        <div className="flex-1 min-w-0">
                          <span className="truncate block">{b.kb_name}</span>
                          {(b.content_count || b.base_type) && (
                            <span className="text-[9px] text-slate-400">{b.content_count || 0} 篇 · {b.base_type || ""}</span>
                          )}
                        </div>
                        <code className="ml-auto text-[9px] text-slate-400 flex-shrink-0">{b.kb_id.slice(0, 8)}...</code>
                      </button>
                    ))}
                  </div>
                )}
                {imaBases.length === 0 && !isLoadingBases && imaClientId && imaApiKey && (
                  <div className="mt-2 text-[10px] text-slate-400">点击"列出我的知识库"查看可用知识库</div>
                )}
              </div>
            </div>

            {imaMsg && (
              <div className={`mt-3 p-2.5 rounded-lg text-xs flex items-center gap-2 ${
                imaMsg.type === "success" ? "bg-emerald-50 text-emerald-700 border border-emerald-100" : "bg-red-50 text-red-700 border border-red-100"
              }`}>
                {imaMsg.type === "success" ? <Check className="w-4 h-4" /> : <AlertCircle className="w-4 h-4" />}
                <span>{imaMsg.text}</span>
              </div>
            )}

            <button
              onClick={handleSaveIma}
              disabled={isSavingIma}
              className="mt-3 w-full flex items-center justify-center gap-2 py-2.5 bg-[#1564c3] hover:bg-[#0d4a9e] text-white font-semibold rounded-xl text-sm transition-colors disabled:opacity-50"
            >
              {isSavingIma ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
              保存 IMA 配置
            </button>

            {/* 测试搜索 */}
            <div className="mt-3 p-3 bg-[#F9FAFB] border border-slate-200 rounded-xl">
              <label className="block text-xs font-semibold text-slate-500 mb-1.5">测试搜索</label>
              <div className="flex gap-2">
                <input
                  type="text"
                  value={imaTestQuery}
                  onChange={(e) => setImaTestQuery(e.target.value)}
                  placeholder="输入关键词测试 IMA 检索"
                  className="flex-1 px-3 py-2 bg-white border border-slate-200 rounded-lg text-xs focus:outline-none focus:ring-1 focus:ring-[#1564c3]"
                />
                <button
                  type="button"
                  onClick={handleTestSearch}
                  disabled={isTestingIma || !imaTestQuery.trim()}
                  className="px-3 py-2 bg-slate-700 hover:bg-slate-800 text-white rounded-lg text-xs font-semibold flex items-center gap-1 disabled:opacity-50"
                >
                  {isTestingIma ? <Loader2 className="w-3 h-3 animate-spin" /> : <Search className="w-3 h-3" />}
                  搜索
                </button>
              </div>
              {imaTestResult !== null && (
                <div className="mt-2 text-[11px] text-slate-600">
                  {imaTestResult.length === 0 ? (
                    <span className="text-slate-400">无匹配结果</span>
                  ) : (
                    <div className="space-y-1.5 max-h-32 overflow-y-auto">
                      {imaTestResult.slice(0, 5).map((r: any, i: number) => (
                        <div key={i} className="p-2 bg-white border border-slate-100 rounded">
                          <div className="font-bold text-slate-700 truncate">{r.title}</div>
                          {r.highlight_content && (
                            <div className="text-[10px] text-slate-400 mt-0.5 line-clamp-2">{r.highlight_content}</div>
                          )}
                        </div>
                      ))}
                      {imaTestResult.length > 5 && (
                        <div className="text-[10px] text-slate-400 text-center">共 {imaTestResult.length} 条结果，仅显示前 5 条</div>
                      )}
                    </div>
                  )}
                </div>
              )}
            </div>
          </section>

          {/* ===== Obsidian 本地知识库配置 ===== */}
          <section>
            <h3 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-3">Obsidian 本地知识库</h3>
            <div className="space-y-3 p-4 bg-[#F9FAFB] border border-slate-200 rounded-xl">
              {/* 状态指示 */}
              <div className="flex items-center gap-2">
                <span className={`w-2 h-2 rounded-full ${obsidianConfigured ? "bg-emerald-500 animate-pulse" : "bg-slate-300"}`} />
                <span className="text-xs font-medium text-slate-600">
                  {obsidianConfigured ? `已连接（${obsidianNoteCount} 篇笔记）` : "未连接"}
                </span>
              </div>

              {/* Vault 路径输入 */}
              <div>
                <label className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block mb-1">Vault 路径</label>
                <input
                  type="text"
                  value={obsidianPath}
                  onChange={(e) => setObsidianPath(e.target.value)}
                  placeholder="如 G:/桌面/党建问答项目/obsidian知识库"
                  className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:border-[#1564c3] focus:ring-1 focus:ring-[#1564c3]/20"
                />
              </div>

              {/* 消息提示 */}
              {obsidianMsg && (
                <div className={`flex items-center gap-2 px-3 py-2 rounded-lg text-xs ${
                  obsidianMsg.type === "success" ? "bg-emerald-50 text-emerald-700 border border-emerald-100" : "bg-red-50 text-red-700 border border-red-100"
                }`}>
                  {obsidianMsg.type === "success" ? <Check className="w-3.5 h-3.5" /> : <AlertCircle className="w-3.5 h-3.5" />}
                  <span>{obsidianMsg.text}</span>
                </div>
              )}

              {/* 操作按钮 */}
              <div className="flex items-center gap-2">
                <button
                  onClick={handleSaveObsidian}
                  disabled={isSavingObsidian}
                  className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-white bg-[#1564c3] hover:bg-[#0d4a9e] rounded-lg disabled:opacity-50 transition-colors"
                >
                  {isSavingObsidian ? <Loader2 className="w-3 h-3 animate-spin" /> : <Save className="w-3 h-3" />}
                  保存配置
                </button>
                <button
                  onClick={handleReloadObsidian}
                  disabled={!obsidianConfigured}
                  className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-600 bg-white hover:bg-slate-50 border border-slate-200 rounded-lg disabled:opacity-50 transition-colors"
                >
                  <RefreshCw className="w-3 h-3" />
                  重新加载
                </button>
              </div>
            </div>
          </section>

          {/* ===== 知识库来源开关 ===== */}
          <section>
            <h3 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-3">知识库来源开关</h3>
            <div className="space-y-3 p-4 bg-[#F9FAFB] border border-slate-200 rounded-xl">
              <p className="text-[10px] text-slate-400 leading-relaxed">
                💡 两个都开启时以 Obsidian 为主；两个都关闭时，对话框开启知识库将提示无可用知识库。
              </p>

              {/* Obsidian 开关 */}
              <div className="flex items-center justify-between p-3 bg-white border border-slate-200 rounded-lg">
                <div className="flex items-center gap-2.5">
                  <span className={`w-2 h-2 rounded-full ${obsidianConfigured ? "bg-emerald-500" : "bg-slate-300"}`} />
                  <div>
                    <p className="text-sm font-medium text-slate-700">Obsidian 本地知识库</p>
                    <p className="text-[10px] text-slate-400">
                      {obsidianConfigured ? `${obsidianNoteCount} 篇笔记 · 主检索源` : "未配置"}
                    </p>
                  </div>
                </div>
                <button
                  onClick={() => handleToggleKnowledgeSource("obsidian", !obsidianEnabled)}
                  disabled={!obsidianConfigured}
                  className={`relative w-10 h-5 rounded-full transition-colors disabled:opacity-30 ${
                    obsidianEnabled ? "bg-[#1564c3]" : "bg-slate-300"
                  }`}
                >
                  <span className={`absolute left-0.5 top-0.5 w-4 h-4 bg-white rounded-full shadow-sm transition-transform ${
                    obsidianEnabled ? "translate-x-4" : "translate-x-0"
                  }`} />
                </button>
              </div>

              {/* IMA 开关 */}
              <div className="flex items-center justify-between p-3 bg-white border border-slate-200 rounded-lg">
                <div className="flex items-center gap-2.5">
                  <span className={`w-2 h-2 rounded-full ${sysSettings?.ima ? "bg-emerald-500" : "bg-slate-300"}`} />
                  <div>
                    <p className="text-sm font-medium text-slate-700">IMA 云端知识库</p>
                    <p className="text-[10px] text-slate-400">
                      {sysSettings?.ima ? "已配置 · 辅助检索源" : "未配置"}
                    </p>
                  </div>
                </div>
                <button
                  onClick={() => handleToggleKnowledgeSource("ima", !imaEnabled)}
                  disabled={!sysSettings?.ima}
                  className={`relative w-10 h-5 rounded-full transition-colors disabled:opacity-30 ${
                    imaEnabled ? "bg-[#1564c3]" : "bg-slate-300"
                  }`}
                >
                  <span className={`absolute left-0.5 top-0.5 w-4 h-4 bg-white rounded-full shadow-sm transition-transform ${
                    imaEnabled ? "translate-x-4" : "translate-x-0"
                  }`} />
                </button>
              </div>

              {/* 状态提示 */}
              {!imaEnabled && !obsidianEnabled && (
                <div className="flex items-center gap-2 px-3 py-2 bg-amber-50 border border-amber-200 rounded-lg text-xs text-amber-700">
                  <AlertCircle className="w-3.5 h-3.5" />
                  <span>两个知识库都已关闭，对话时将无法使用知识库检索</span>
                </div>
              )}
              {obsidianEnabled && imaEnabled && obsidianConfigured && (
                <div className="flex items-center gap-2 px-3 py-2 bg-blue-50 border border-blue-200 rounded-lg text-xs text-blue-700">
                  <Check className="w-3.5 h-3.5" />
                  <span>两个知识库均已开启，将以 Obsidian 为主检索源</span>
                </div>
              )}
            </div>
          </section>
          </>)}

          {/* ===== 可选模型说明 ===== */}
          <section>
            <h3 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-3">对话可选模型</h3>
            <div className="space-y-2">
              {sysSettings?.models.map((m) => (
                <div key={m.id} className="flex items-start gap-3 p-3 bg-[#F9FAFB] border border-slate-200 rounded-xl">
                  <div className={`w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0 ${
                    m.id === "deepseek-chat" ? "bg-[#1564c3]/10 text-[#1564c3]" : "bg-amber-100 text-amber-600"
                  }`}>
                    {m.id === "deepseek-chat" ? <Zap className="w-4 h-4" /> : <Brain className="w-4 h-4" />}
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="text-sm font-bold text-slate-800">{m.name}</div>
                    <div className="text-xs text-slate-400 mt-0.5">{m.desc}</div>
                    <code className="text-[10px] text-slate-400 font-mono">{m.id}</code>
                  </div>
                </div>
              ))}
              <p className="text-[10px] text-slate-400 px-1">
                在对话页面底部可切换"快速回答"与"思考模式"
              </p>
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
