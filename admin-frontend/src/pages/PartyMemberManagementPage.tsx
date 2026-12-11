import React, { useState, useEffect, useMemo } from "react";
import {
  Users, Search, Edit3, Save, X, Loader2, AlertCircle, Check, Filter, Download, Upload, FileSpreadsheet, Activity,
} from "lucide-react";
import {
  getAllProfiles, updateUserProfile,
  previewMemberImport, commitMemberImport,
  getDeepSeekUsage,
  type UserProfilePair, type PartyMemberProfileData, type MemberImportPreview, type DeepSeekUserUsage,
} from "../utils/api";

// 政治面貌选项
const POLITICAL_STATUS_OPTIONS = [
  "群众", "共青团员", "入党申请人", "入党积极分子", "发展对象", "预备党员", "正式党员",
];

// 党员发展时间线字段配置
const TIMELINE_FIELDS: { key: keyof PartyMemberProfileData; label: string }[] = [
  { key: "application_date", label: "递交申请书" },
  { key: "tuanya_tuiyou_date", label: "团委推优" },
  { key: "activist_date", label: "确定为积极分子" },
  { key: "activist_training_date", label: "积极分子党校毕业" },
  { key: "development_date", label: "确定为发展对象" },
  { key: "preparatory_date", label: "确定为预备党员" },
  { key: "full_member_date", label: "预备党员转正" },
];

// 基本信息字段（学号除外——学号从 users 表读取，不可编辑）
const BASIC_FIELDS: { key: keyof PartyMemberProfileData; label: string; type?: string }[] = [
  { key: "department", label: "院系" },
  { key: "major_class", label: "专业班级" },
  { key: "enrollment_date", label: "入学日期", type: "date" },
  { key: "gender", label: "性别" },
  { key: "ethnicity", label: "民族" },
  { key: "birth_date", label: "出生日期", type: "date" },
  { key: "hometown", label: "籍贯" },
  { key: "phone", label: "联系电话" },
  { key: "email", label: "邮箱" },
  { key: "party_branch", label: "所属党支部" },
  { key: "introducer", label: "入党介绍人" },
];

export default function PartyMemberManagementPage() {
  const [data, setData] = useState<UserProfilePair[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editForm, setEditForm] = useState<PartyMemberProfileData | null>(null);
  const [saving, setSaving] = useState(false);
  const [saveMsg, setSaveMsg] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [showImport, setShowImport] = useState(false);
  const [importFile, setImportFile] = useState<File | null>(null);
  const [importPreview, setImportPreview] = useState<MemberImportPreview | null>(null);
  const [importing, setImporting] = useState(false);
  const [createWorkflows, setCreateWorkflows] = useState(true);
  const [usageHours, setUsageHours] = useState(720);
  const [usageByUser, setUsageByUser] = useState<Record<number, DeepSeekUserUsage>>({});

  const handlePreviewImport = async (file: File) => {
    setImportFile(file);
    setImportPreview(null);
    setImporting(true);
    try {
      setImportPreview(await previewMemberImport(file));
    } catch (err: any) {
      setSaveMsg({ type: "error", text: err.message || "表格预览失败" });
    } finally {
      setImporting(false);
    }
  };

  const handleCommitImport = async () => {
    if (!importFile || !importPreview || importPreview.invalid_count > 0) return;
    setImporting(true);
    try {
      const result = await commitMemberImport(importFile, createWorkflows);
      setSaveMsg({ type: "success", text: `成功创建 ${result.created_count} 个账号及党员档案` });
      setShowImport(false);
      setImportFile(null);
      setImportPreview(null);
      await loadData();
    } catch (err: any) {
      setSaveMsg({ type: "error", text: err.message || "批量导入失败" });
    } finally {
      setImporting(false);
    }
  };

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [result, usage] = await Promise.all([getAllProfiles(), getDeepSeekUsage(usageHours)]);
      setData(result);
      setUsageByUser(Object.fromEntries(usage.by_user.filter(x => x.user_id !== null).map(x => [x.user_id as number, x])));
    } catch (err: any) {
      setError(err.message || "加载失败");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [usageHours]);

  // 过滤后的数据
  const filteredData = useMemo(() => {
    let result = data;
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase();
      result = result.filter((item) => {
        const name = item.user.display_name || item.user.username || "";
        const sid = item.user.student_id || "";
        const dept = item.profile?.department || "";
        return (
          name.toLowerCase().includes(q) ||
          sid.toLowerCase().includes(q) ||
          dept.toLowerCase().includes(q)
        );
      });
    }
    if (statusFilter !== "all") {
      result = result.filter((item) => {
        const ps = item.profile?.political_status || "群众";
        return ps === statusFilter;
      });
    }
    return result;
  }, [data, searchQuery, statusFilter]);

  // 统计数据
  const stats = useMemo(() => {
    const total = data.length;
    const formal = data.filter((d) => d.profile?.political_status === "正式党员").length;
    const preparatory = data.filter((d) => d.profile?.political_status === "预备党员").length;
    const developing = data.filter((d) => d.profile?.political_status === "发展对象").length;
    const activist = data.filter((d) => d.profile?.political_status === "入党积极分子").length;
    return { total, formal, preparatory, developing, activist };
  }, [data]);

  // 开始编辑
  const handleStartEdit = (item: UserProfilePair) => {
    if (!item.profile) {
      // 没有档案，创建空表单
      setEditForm({
        id: 0, user_id: item.user.id, student_id: item.user.student_id,
        department: "", major_class: "", enrollment_date: null,
        gender: "", ethnicity: "", birth_date: null, hometown: "",
        phone: "", email: "", political_status: "群众",
        application_date: null, tuanya_tuiyou_date: null,
        activist_date: null, activist_training_date: null,
        development_date: null, preparatory_date: null, full_member_date: null,
        party_branch: "", introducer: "",
        created_at: null, updated_at: null,
      });
    } else {
      setEditForm({ ...item.profile });
    }
    setEditingId(item.user.id);
    setSaveMsg(null);
  };

  const handleCancelEdit = () => {
    setEditingId(null);
    setEditForm(null);
    setSaveMsg(null);
  };

  // 保存
  const handleSave = async () => {
    if (!editForm) return;
    setSaving(true);
    setSaveMsg(null);
    try {
      const userId = editingId!;
      // 把 null 值的日期字段转为可序列化格式
      const payload: Record<string, any> = {};
      const allFields = [
        ...BASIC_FIELDS.map((f) => f.key),
        ...TIMELINE_FIELDS.map((f) => f.key),
        "political_status",
      ];
      for (const key of allFields) {
        const val = (editForm as any)[key];
        if (val !== null && val !== undefined) {
          payload[key] = val;
        }
      }
      await updateUserProfile(userId, payload);
      setSaveMsg({ type: "success", text: "保存成功" });
      // 重新加载数据
      await loadData();
      setEditingId(null);
      setEditForm(null);
    } catch (err: any) {
      setSaveMsg({ type: "error", text: err.message || "保存失败" });
    } finally {
      setSaving(false);
    }
  };

  // 更新表单字段
  const updateField = (key: keyof PartyMemberProfileData, value: string) => {
    if (!editForm) return;
    setEditForm({ ...editForm, [key]: value || null });
  };

  // 导出 CSV
  const handleExport = () => {
    const headers = ["学号", "姓名", "政治面貌", "院系", "专业班级", "联系电话", "Token调用次数", "输入Token", "输出Token", "合计Token", "最近使用", "递交申请书", "积极分子", "发展对象", "预备党员", "转正"];
    const rows = filteredData.map((item) => {
      const p = item.profile;
      const usage = usageByUser[item.user.id];
      return [
        item.user.student_id,
        item.user.display_name || item.user.username,
        p?.political_status || "群众",
        p?.department || "",
        p?.major_class || "",
        p?.phone || "",
        usage?.calls || 0,
        usage?.prompt_tokens || 0,
        usage?.completion_tokens || 0,
        usage?.total_tokens || 0,
        usage?.last_used_at || "",
        p?.application_date || "",
        p?.activist_date || "",
        p?.development_date || "",
        p?.preparatory_date || "",
        p?.full_member_date || "",
      ];
    });
    const csv = [headers, ...rows].map((row) => row.map((c) => `"${c}"`).join(",")).join("\n");
    const blob = new Blob(["\ufeff" + csv], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `党员档案_${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loader2 className="w-6 h-6 animate-spin text-[#1564c3]" />
        <span className="ml-2 text-gray-500">加载党员数据中...</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-6">
        <div className="bg-red-50 border border-red-200 rounded-lg p-4 flex items-center gap-2 text-red-700">
          <AlertCircle className="w-5 h-5" />
          <span>{error}</span>
        </div>
        <button onClick={loadData} className="mt-3 px-4 py-2 bg-[#1564c3] text-white rounded-lg text-sm">
          重新加载
        </button>
      </div>
    );
  }

  return (
    <div className="p-6 max-w-7xl mx-auto">
      {/* 页头 */}
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-gray-800 flex items-center gap-2">
            <Users className="w-5 h-5 text-[#1564c3]" />
            党员档案管理
          </h1>
          <p className="text-sm text-gray-500 mt-0.5">
            共 {stats.total} 人 · 正式党员 {stats.formal} · 预备党员 {stats.preparatory} · 发展对象 {stats.developing} · 积极分子 {stats.activist}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select value={usageHours} onChange={e => setUsageHours(Number(e.target.value))} className="px-3 py-2 text-xs border border-slate-200 rounded-lg bg-white" title="Token统计周期">
            <option value={168}>Token：最近7天</option><option value={720}>Token：最近30天</option><option value={2160}>Token：最近90天</option><option value={8760}>Token：最近一年</option>
          </select>
          <button onClick={() => setShowImport(true)} className="flex items-center gap-1.5 px-3 py-2 text-xs font-medium text-white bg-[#1564c3] hover:bg-[#0f55aa] rounded-lg transition-colors">
            <Upload className="w-3.5 h-3.5" />批量导入党员
          </button>
          <button onClick={handleExport} className="flex items-center gap-1.5 px-3 py-2 text-xs font-medium text-slate-600 bg-white hover:bg-slate-50 border border-slate-200 rounded-lg transition-colors">
            <Download className="w-3.5 h-3.5" />导出 CSV
          </button>
        </div>
      </div>

      {/* 数据来源提示 */}
      <div className="bg-emerald-50 border border-emerald-200 rounded-lg p-3 mb-4 flex items-center gap-2">
        <Check className="w-4 h-4 text-emerald-500" />
        <p className="text-xs text-emerald-700">
          数据来源：已接入后端真实数据库，实时同步所有注册用户的党员档案。
        </p>
      </div>

      {/* 搜索 + 筛选 */}
      <div className="flex items-center gap-3 mb-4">
        <div className="relative flex-1 max-w-xs">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="搜索学号 / 姓名 / 院系..."
            className="w-full pl-9 pr-3 py-2 bg-white border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-1 focus:ring-[#1564c3] focus:border-[#1564c3]"
          />
        </div>
        <div className="flex items-center gap-2">
          <Filter className="w-4 h-4 text-gray-400" />
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-2 bg-white border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-1 focus:ring-[#1564c3]"
          >
            <option value="all">全部面貌</option>
            {POLITICAL_STATUS_OPTIONS.map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
        </div>
      </div>

      {/* 保存提示 */}
      {saveMsg && (
        <div className={`mb-3 p-3 rounded-lg text-xs flex items-center gap-2 ${
          saveMsg.type === "success"
            ? "bg-emerald-50 text-emerald-700 border border-emerald-100"
            : "bg-red-50 text-red-700 border border-red-100"
        }`}>
          {saveMsg.type === "success" ? <Check className="w-4 h-4" /> : <AlertCircle className="w-4 h-4" />}
          <span>{saveMsg.text}</span>
        </div>
      )}

      {/* 党员列表表格 */}
      <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-slate-50 border-b border-slate-200">
                <th className="px-4 py-3 text-left text-xs font-bold text-slate-500 uppercase tracking-wider">学号</th>
                <th className="px-4 py-3 text-left text-xs font-bold text-slate-500 uppercase tracking-wider">姓名</th>
                <th className="px-4 py-3 text-left text-xs font-bold text-slate-500 uppercase tracking-wider">政治面貌</th>
                <th className="px-4 py-3 text-left text-xs font-bold text-slate-500 uppercase tracking-wider">院系/班级</th>
                <th className="px-4 py-3 text-left text-xs font-bold text-slate-500 uppercase tracking-wider">联系电话</th>
                <th className="px-4 py-3 text-left text-xs font-bold text-slate-500 uppercase tracking-wider">关键时间</th>
                <th className="px-4 py-3 text-left text-xs font-bold text-slate-500 uppercase tracking-wider">Token消耗</th>
                <th className="px-4 py-3 text-center text-xs font-bold text-slate-500 uppercase tracking-wider">操作</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filteredData.map((item) => {
                const isEditing = editingId === item.user.id;
                const p = item.profile;
                const name = item.user.display_name || item.user.username || "—";
                const statusColor = p?.political_status === "正式党员" ? "bg-red-50 text-red-700"
                  : p?.political_status === "预备党员" ? "bg-orange-50 text-orange-700"
                  : p?.political_status === "发展对象" ? "bg-blue-50 text-blue-700"
                  : p?.political_status === "入党积极分子" ? "bg-green-50 text-green-700"
                  : "bg-gray-50 text-gray-600";
                const usage = usageByUser[item.user.id];

                return (
                  <tr key={item.user.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 font-mono text-xs text-slate-600">{item.user.student_id}</td>
                    <td className="px-4 py-3 font-medium text-gray-800">
                      {name}
                      {item.user.role === "admin" && (
                        <span className="ml-1 text-[10px] text-[#1564c3] bg-[#1564c3]/10 px-1 py-0.5 rounded">管理员</span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <span className={`text-xs font-medium px-2 py-1 rounded-full ${statusColor}`}>
                        {p?.political_status || "群众"}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      {p?.department || "—"}
                      {p?.major_class && <span className="text-slate-400"> / {p.major_class}</span>}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">{p?.phone || "—"}</td>
                    <td className="px-4 py-3 text-xs text-slate-500">
                      {p?.preparatory_date ? (
                        <span>预备: {p.preparatory_date.slice(0, 10)}</span>
                      ) : p?.development_date ? (
                        <span>发展对象: {p.development_date.slice(0, 10)}</span>
                      ) : p?.activist_date ? (
                        <span>积极分子: {p.activist_date.slice(0, 10)}</span>
                      ) : p?.application_date ? (
                        <span>申请书: {p.application_date.slice(0, 10)}</span>
                      ) : (
                        <span className="text-slate-300">—</span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-xs min-w-[150px]">
                      {usage ? <div className="space-y-1"><div className="flex items-center gap-1 text-[#1564c3] font-bold"><Activity className="w-3.5 h-3.5"/>{usage.total_tokens.toLocaleString("zh-CN")} Token</div><div className="text-[11px] text-slate-400">{usage.calls}次 · 输入{usage.prompt_tokens.toLocaleString("zh-CN")} / 输出{usage.completion_tokens.toLocaleString("zh-CN")}</div><div className="text-[10px] text-slate-400">最近：{usage.last_used_at || "—"}</div></div> : <span className="text-slate-300">暂无调用</span>}
                    </td>
                    <td className="px-4 py-3 text-center">
                      {isEditing ? (
                        <div className="flex items-center justify-center gap-1">
                          <button
                            onClick={handleSave}
                            disabled={saving}
                            className="p-1.5 text-emerald-600 hover:bg-emerald-50 rounded-lg disabled:opacity-50"
                            title="保存"
                          >
                            {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
                          </button>
                          <button
                            onClick={handleCancelEdit}
                            className="p-1.5 text-red-500 hover:bg-red-50 rounded-lg"
                            title="取消"
                          >
                            <X className="w-4 h-4" />
                          </button>
                        </div>
                      ) : (
                        <button
                          onClick={() => handleStartEdit(item)}
                          className="p-1.5 text-[#1564c3] hover:bg-[#1564c3]/5 rounded-lg"
                          title="编辑"
                        >
                          <Edit3 className="w-4 h-4" />
                        </button>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        {filteredData.length === 0 && (
          <div className="py-12 text-center text-gray-400 text-sm">
            没有符合条件的记录
          </div>
        )}
      </div>

      {/* 编辑面板 */}
      {editingId && editForm && (
        <div className="fixed inset-0 bg-black bg-opacity-40 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-2xl shadow-2xl max-w-3xl w-full max-h-[85vh] overflow-y-auto">
            {/* 面板头 */}
            <div className="sticky top-0 bg-white border-b border-slate-200 px-6 py-4 flex items-center justify-between rounded-t-2xl">
              <h2 className="text-lg font-bold text-gray-800">
                编辑党员档案 · {editForm.student_id}
              </h2>
              <button onClick={handleCancelEdit} className="p-1 text-gray-400 hover:text-gray-600">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-6 space-y-6">
              {/* 政治面貌 */}
              <section>
                <h3 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-3">政治面貌</h3>
                <select
                  value={editForm.political_status}
                  onChange={(e) => updateField("political_status", e.target.value)}
                  className="w-full max-w-xs px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-1 focus:ring-[#1564c3]"
                >
                  {POLITICAL_STATUS_OPTIONS.map((s) => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
              </section>

              {/* 基本信息 */}
              <section>
                <h3 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-3">基本信息</h3>
                <div className="grid grid-cols-3 gap-3">
                  {/* 学号：只读，从 users 表同步 */}
                  <div>
                    <label className="block text-xs font-semibold text-slate-500 mb-1">
                      学号 <span className="text-[10px] text-slate-300 font-normal">（不可修改）</span>
                    </label>
                    <input
                      type="text"
                      value={editForm.student_id || ""}
                      disabled
                      className="w-full px-3 py-2 bg-slate-100 border border-slate-200 rounded-lg text-sm text-slate-500 cursor-not-allowed"
                    />
                  </div>
                  {BASIC_FIELDS.map((field) => (
                    <div key={field.key}>
                      <label className="block text-xs font-semibold text-slate-500 mb-1">{field.label}</label>
                      <input
                        type={field.type || "text"}
                        value={(editForm[field.key] as string) || ""}
                        onChange={(e) => updateField(field.key, e.target.value)}
                        className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-1 focus:ring-[#1564c3]"
                      />
                    </div>
                  ))}
                </div>
              </section>

              {/* 党员发展时间线 */}
              <section>
                <h3 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-3">党员发展时间线</h3>
                <div className="grid grid-cols-3 gap-3">
                  {TIMELINE_FIELDS.map((field) => (
                    <div key={field.key}>
                      <label className="block text-xs font-semibold text-slate-500 mb-1">{field.label}</label>
                      <input
                        type="date"
                        value={(editForm[field.key] as string)?.slice(0, 10) || ""}
                        onChange={(e) => updateField(field.key, e.target.value)}
                        className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-1 focus:ring-[#1564c3]"
                      />
                    </div>
                  ))}
                </div>
              </section>

              {/* 保存提示 */}
              {saveMsg && (
                <div className={`p-3 rounded-lg text-xs flex items-center gap-2 ${
                  saveMsg.type === "success"
                    ? "bg-emerald-50 text-emerald-700 border border-emerald-100"
                    : "bg-red-50 text-red-700 border border-red-100"
                }`}>
                  {saveMsg.type === "success" ? <Check className="w-4 h-4" /> : <AlertCircle className="w-4 h-4" />}
                  <span>{saveMsg.text}</span>
                </div>
              )}
            </div>

            {/* 面板底部按钮 */}
            <div className="sticky bottom-0 bg-white border-t border-slate-200 px-6 py-4 flex justify-end gap-3 rounded-b-2xl">
              <button
                onClick={handleCancelEdit}
                className="px-4 py-2 border border-slate-300 rounded-lg text-sm text-slate-600 hover:bg-slate-50"
              >
                取消
              </button>
              <button
                onClick={handleSave}
                disabled={saving}
                className="flex items-center gap-1.5 px-4 py-2 bg-[#1564c3] hover:bg-[#0d4a9e] text-white rounded-lg text-sm font-medium disabled:opacity-50"
              >
                {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
                {saving ? "保存中..." : "保存档案"}
              </button>
            </div>
          </div>
        </div>
      )}

      {showImport && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-2xl shadow-2xl max-w-4xl w-full max-h-[88vh] overflow-y-auto">
            <div className="sticky top-0 bg-white border-b border-slate-200 px-6 py-4 flex items-center justify-between">
              <div>
                <h2 className="text-lg font-bold text-gray-800 flex items-center gap-2"><FileSpreadsheet className="w-5 h-5 text-[#1564c3]" />批量导入党员信息</h2>
                <p className="text-xs text-slate-500 mt-1">先校验预览，确认无误后再创建账号。学号将作为初始密码。</p>
              </div>
              <button onClick={() => setShowImport(false)} className="p-2 hover:bg-slate-100 rounded-lg"><X className="w-5 h-5" /></button>
            </div>
            <div className="p-6 space-y-4">
              <label className="block border-2 border-dashed border-slate-300 hover:border-[#1564c3] rounded-xl p-6 text-center cursor-pointer">
                <input type="file" accept=".xlsx" className="hidden" onChange={(e) => e.target.files?.[0] && handlePreviewImport(e.target.files[0])} />
                <Upload className="w-7 h-7 mx-auto text-[#1564c3] mb-2" />
                <div className="text-sm font-medium text-slate-700">{importFile?.name || "选择党员信息表（.xlsx）"}</div>
                <div className="text-xs text-slate-400 mt-1">必填列：学号、姓名；支持支部、电话及发展时间线字段</div>
              </label>

              {importing && <div className="flex items-center justify-center py-4 text-sm text-slate-500"><Loader2 className="w-4 h-4 animate-spin mr-2" />正在处理表格…</div>}

              {importPreview && (
                <>
                  <div className={`rounded-lg p-3 text-sm ${importPreview.invalid_count ? "bg-amber-50 text-amber-800 border border-amber-200" : "bg-emerald-50 text-emerald-700 border border-emerald-200"}`}>
                    识别工作表「{importPreview.sheet}」：有效 {importPreview.valid_count} 人，错误 {importPreview.invalid_count} 人。
                    {importPreview.invalid_count > 0 && " 请先补齐学号或修正错误，系统不会部分导入。"}
                  </div>
                  <div className="border border-slate-200 rounded-lg overflow-x-auto max-h-72">
                    <table className="w-full text-xs">
                      <thead className="sticky top-0 bg-slate-50"><tr><th className="p-2 text-left">Excel行</th><th className="p-2 text-left">学号</th><th className="p-2 text-left">姓名</th><th className="p-2 text-left">党支部</th><th className="p-2 text-left">发展对象时间</th><th className="p-2 text-left">校验</th></tr></thead>
                      <tbody>{importPreview.rows.map((row) => <tr key={row.row} className="border-t border-slate-100"><td className="p-2">{row.row}</td><td className="p-2 font-mono">{row.student_id || "—"}</td><td className="p-2">{row.name}</td><td className="p-2">{row.party_branch || "—"}</td><td className="p-2">{row.development_date || "—"}</td><td className={`p-2 ${row.errors.length ? "text-red-600" : "text-emerald-600"}`}>{row.errors.join("；") || "通过"}</td></tr>)}</tbody>
                    </table>
                  </div>
                  <label className="flex items-center gap-2 text-sm text-slate-700"><input type="checkbox" checked={createWorkflows} onChange={(e) => setCreateWorkflows(e.target.checked)} />为每位导入人员创建“接收预备党员及转正”标准流程</label>
                  <div className="bg-red-50 border border-red-100 rounded-lg p-3 text-xs text-red-700">安全提示：初始密码等于学号，仅用于首次登录；后续应增加首次登录强制修改密码。</div>
                  <div className="flex justify-end gap-2"><button onClick={() => setShowImport(false)} className="px-4 py-2 text-sm border border-slate-200 rounded-lg">取消</button><button disabled={importing || importPreview.invalid_count > 0 || importPreview.valid_count === 0} onClick={handleCommitImport} className="px-4 py-2 text-sm text-white bg-[#1564c3] rounded-lg disabled:opacity-40">确认创建 {importPreview.valid_count} 个账号</button></div>
                </>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
