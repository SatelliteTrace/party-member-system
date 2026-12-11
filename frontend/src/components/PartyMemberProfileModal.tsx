import React, { useState, useEffect } from "react";
import { motion } from "motion/react";
import {
  X, Save, Loader2, FileText, User, Calendar, Users, Building2
} from "lucide-react";
import { UserProfile, PartyMemberProfile, PoliticalStatus } from "../types";

interface PartyMemberProfileModalProps {
  user: UserProfile;
  onClose: () => void;
  onUpdateSuccess: (profile: PartyMemberProfile) => void;
}

const POLITICAL_STATUSES: PoliticalStatus[] = [
  "群众", "共青团员", "入党申请人", "入党积极分子",
  "发展对象", "预备党员", "正式党员",
];

// 日期转为 input[type=date] 格式
function toDateInput(d: string | null | undefined): string {
  if (!d) return "";
  try {
    return new Date(d).toISOString().split("T")[0];
  } catch {
    return "";
  }
}

export default function PartyMemberProfileModal({
  user,
  onClose,
  onUpdateSuccess,
}: PartyMemberProfileModalProps) {
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [profile, setProfile] = useState<PartyMemberProfile | null>(null);
  const [error, setError] = useState<string | null>(null);

  const getAuthHeaders = () => {
    const token = localStorage.getItem("access_token");
    return token ? { Authorization: `Bearer ${token}` } : {};
  };

  // 加载档案
  useEffect(() => {
    (async () => {
      try {
        const res = await fetch("/api/profile/party-member", {
          headers: getAuthHeaders(),
        });
        if (!res.ok) throw new Error("加载失败");
        const data = await res.json();
        setProfile(data);
      } catch (err) {
        setError(err instanceof Error ? err.message : "加载档案失败");
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const handleSave = async () => {
    if (!profile) return;
    setSaving(true);
    setError(null);
    try {
      // 学号以 users 表为准，不发送 profile.student_id
      const { student_id, ...payload } = profile;
      const res = await fetch("/api/profile/party-member", {
        method: "PUT",
        headers: { "Content-Type": "application/json", ...getAuthHeaders() },
        body: JSON.stringify(payload),
      });
      if (!res.ok) throw new Error("保存失败");
      const updated = await res.json();
      setProfile(updated);
      onUpdateSuccess(updated);
      setTimeout(() => onClose(), 800);
    } catch (err) {
      setError(err instanceof Error ? err.message : "保存档案失败");
    } finally {
      setSaving(false);
    }
  };

  const updateField = (field: keyof PartyMemberProfile, value: any) => {
    setProfile((prev) => prev ? { ...prev, [field]: value } : prev);
  };

  if (loading) {
    return (
      <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center">
        <Loader2 className="w-8 h-8 text-[#1564c3] animate-spin" />
      </div>
    );
  }

  return (
    <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
      <motion.div
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        exit={{ opacity: 0, scale: 0.95 }}
        className="bg-white rounded-2xl shadow-2xl w-full max-w-2xl max-h-[90vh] flex flex-col overflow-hidden"
      >
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-100 bg-gradient-to-r from-[#1564c3]/5 to-transparent">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-[#1564c3]/10 flex items-center justify-center">
              <FileText className="w-5 h-5 text-[#1564c3]" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-gray-800">我的个人档案</h2>
              <p className="text-xs text-gray-500">个人信息 · 政治面貌 · 发展时间线</p>
            </div>
          </div>
          <button onClick={onClose} className="p-2 rounded-lg hover:bg-gray-100 text-gray-400">
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto px-6 py-5 space-y-5">
          {error && (
            <div className="bg-red-50 border border-red-200 rounded-lg p-3 text-sm text-red-600">
              {error}
            </div>
          )}

          {profile && (
            <>
              {/* 1. 学生基本信息 */}
              <Section title="学生基本信息" icon={<User className="w-4 h-4" />}>
                <div className="grid grid-cols-2 gap-3">
                  {/* 学号：从 users 表读取，不可编辑 */}
                  <div>
                    <label className="text-xs text-gray-400 font-medium block mb-1">
                      学号 <span className="text-[10px] text-gray-300">（注册时绑定，不可修改）</span>
                    </label>
                    <input
                      type="text"
                      value={user.student_id || ""}
                      disabled
                      className="w-full px-3 py-1.5 text-sm border border-slate-200 rounded-lg bg-slate-50 text-slate-500 cursor-not-allowed"
                    />
                  </div>
                  <FormField label="院系" value={profile.department} onChange={(v) => updateField("department", v)} />
                  <FormField label="专业班级" value={profile.major_class} onChange={(v) => updateField("major_class", v)} />
                  <DateField label="入学日期" value={toDateInput(profile.enrollment_date)} onChange={(v) => updateField("enrollment_date", v || null)} />
                </div>
              </Section>

              {/* 2. 人口统计 */}
              <Section title="人口统计" icon={<Users className="w-4 h-4" />}>
                <div className="grid grid-cols-2 gap-3">
                  <SelectField label="性别" value={profile.gender} options={["", "男", "女"]} onChange={(v) => updateField("gender", v)} />
                  <FormField label="民族" value={profile.ethnicity} onChange={(v) => updateField("ethnicity", v)} placeholder="如：汉族" />
                  <DateField label="出生日期" value={toDateInput(profile.birth_date)} onChange={(v) => updateField("birth_date", v || null)} />
                  <FormField label="籍贯" value={profile.hometown} onChange={(v) => updateField("hometown", v)} placeholder="如：北京" />
                  <FormField label="联系电话" value={profile.phone} onChange={(v) => updateField("phone", v)} />
                  <FormField label="邮箱" value={profile.email} onChange={(v) => updateField("email", v)} />
                </div>
              </Section>

              {/* 3. 政治面貌 */}
              <Section title="政治面貌" icon={<Building2 className="w-4 h-4" />}>
                <SelectField
                  label="当前政治面貌"
                  value={profile.political_status}
                  options={POLITICAL_STATUSES}
                  onChange={(v) => updateField("political_status", v)}
                  fullWidth
                />
              </Section>

              {/* 4. 党员发展时间线 */}
              <Section title="党员发展时间线" icon={<Calendar className="w-4 h-4" />}>
                <div className="grid grid-cols-2 gap-3">
                  <DateField label="递交入党申请书" value={toDateInput(profile.application_date)} onChange={(v) => updateField("application_date", v || null)} />
                  <DateField label="团委推优时间" value={toDateInput(profile.tuanya_tuiyou_date)} onChange={(v) => updateField("tuanya_tuiyou_date", v || null)} />
                  <DateField label="确定为积极分子" value={toDateInput(profile.activist_date)} onChange={(v) => updateField("activist_date", v || null)} />
                  <DateField label="积极分子党校毕业" value={toDateInput(profile.activist_training_date)} onChange={(v) => updateField("activist_training_date", v || null)} />
                  <DateField label="确定为发展对象" value={toDateInput(profile.development_date)} onChange={(v) => updateField("development_date", v || null)} />
                  <DateField label="确定为预备党员" value={toDateInput(profile.preparatory_date)} onChange={(v) => updateField("preparatory_date", v || null)} />
                  <DateField label="预备党员转正" value={toDateInput(profile.full_member_date)} onChange={(v) => updateField("full_member_date", v || null)} />
                </div>
              </Section>

              {/* 5. 组织关系 */}
              <Section title="组织关系" icon={<Building2 className="w-4 h-4" />}>
                <div className="grid grid-cols-2 gap-3">
                  <FormField label="所属党支部" value={profile.party_branch} onChange={(v) => updateField("party_branch", v)} placeholder="如：计算机支部" />
                  <FormField label="入党介绍人" value={profile.introducer} onChange={(v) => updateField("introducer", v)} placeholder="如：张老师" />
                </div>
              </Section>
            </>
          )}
        </div>

        {/* Footer */}
        <div className="px-6 py-4 border-t border-gray-100 flex items-center justify-between bg-gray-50/50">
          <p className="text-xs text-gray-400">填写后点击保存，信息将关联到你的账号</p>
          <div className="flex items-center gap-3">
            <button onClick={onClose} className="px-4 py-2 text-sm text-gray-600 hover:bg-gray-100 rounded-lg">
              取消
            </button>
            <button
              onClick={handleSave}
              disabled={saving}
              className="px-5 py-2 text-sm font-medium text-white bg-[#1564c3] hover:bg-[#0d4a9e] rounded-lg disabled:opacity-50 flex items-center gap-2"
            >
              {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
              {saving ? "保存中..." : "保存档案"}
            </button>
          </div>
        </div>
      </motion.div>
    </div>
  );
}

// ===== 子组件 =====
function Section({ title, icon, children }: { title: string; icon: React.ReactNode; children: React.ReactNode }) {
  return (
    <div>
      <h3 className="text-sm font-semibold text-gray-700 mb-2.5 flex items-center gap-2">
        <span className="text-[#1564c3]">{icon}</span>
        {title}
      </h3>
      {children}
    </div>
  );
}

function FormField({ label, value, onChange, placeholder }: { label: string; value: string; onChange: (v: string) => void; placeholder?: string }) {
  return (
    <div>
      <label className="text-xs text-gray-400 font-medium block mb-1">{label}</label>
      <input
        type="text"
        value={value || ""}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        className="w-full px-3 py-1.5 text-sm border border-slate-200 rounded-lg focus:outline-none focus:border-[#1564c3] focus:ring-1 focus:ring-[#1564c3]/20"
      />
    </div>
  );
}

function DateField({ label, value, onChange }: { label: string; value: string; onChange: (v: string) => void }) {
  return (
    <div>
      <label className="text-xs text-gray-400 font-medium block mb-1">{label}</label>
      <input
        type="date"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full px-3 py-1.5 text-sm border border-slate-200 rounded-lg focus:outline-none focus:border-[#1564c3] focus:ring-1 focus:ring-[#1564c3]/20"
      />
    </div>
  );
}

function SelectField({ label, value, options, onChange, fullWidth }: { label: string; value: string; options: string[]; onChange: (v: string) => void; fullWidth?: boolean }) {
  return (
    <div className={fullWidth ? "col-span-2" : ""}>
      <label className="text-xs text-gray-400 font-medium block mb-1">{label}</label>
      <select
        value={value || ""}
        onChange={(e) => onChange(e.target.value)}
        className="w-full px-3 py-1.5 text-sm border border-slate-200 rounded-lg focus:outline-none focus:border-[#1564c3] focus:ring-1 focus:ring-[#1564c3]/20 bg-white"
      >
        {options.map((opt) => (
          <option key={opt} value={opt}>{opt || "请选择"}</option>
        ))}
      </select>
    </div>
  );
}
