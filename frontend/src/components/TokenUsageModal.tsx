import React, { useCallback, useEffect, useState } from "react";
import { Activity, RefreshCw, X } from "lucide-react";

interface UsageRecord {
  id: number; created_at: string; workload: string; feature: string; model: string;
  key_fingerprint: string; request_id: string; prompt_tokens: number;
  completion_tokens: number; total_tokens: number; cache_hit_tokens: number;
  cache_miss_tokens: number; duration_ms: number;
}
interface UsageData {
  period_hours: number;
  summary: { calls: number; prompt_tokens: number; completion_tokens: number; total_tokens: number; cache_hit_tokens: number; cache_miss_tokens: number };
  by_feature: { feature: string; calls: number; prompt_tokens: number; completion_tokens: number; total_tokens: number }[];
  records: UsageRecord[];
}

export default function TokenUsageModal({ onClose }: { onClose: () => void }) {
  const [data, setData] = useState<UsageData | null>(null);
  const [loading, setLoading] = useState(false);
  const [hours, setHours] = useState(24 * 30);
  const load = useCallback(async () => {
    setLoading(true);
    try {
      const token = localStorage.getItem("access_token");
      const res = await fetch(`/api/admin/usage/deepseek?hours=${hours}&limit=500`, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
      if (!res.ok) throw new Error(`读取失败（${res.status}）`);
      setData(await res.json());
    } finally { setLoading(false); }
  }, [hours]);
  useEffect(() => { load(); }, [load]);
  const n = (value: number) => value.toLocaleString("zh-CN");
  const exportCsv = () => {
    if (!data) return;
    const rows = [["时间","功能","业务通道","模型","输入Token","输出Token","合计Token","缓存命中Token","耗时毫秒","密钥指纹"], ...data.records.map(r => [r.created_at,r.feature,r.workload,r.model,r.prompt_tokens,r.completion_tokens,r.total_tokens,r.cache_hit_tokens,r.duration_ms,r.key_fingerprint])];
    const csv = "\uFEFF" + rows.map(row => row.map(value => `"${String(value).replaceAll('"','""')}"`).join(",")).join("\r\n");
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
    const a = document.createElement("a"); a.href = url; a.download = `DeepSeek_Token用量_${new Date().toISOString().slice(0,10)}.csv`; a.click(); URL.revokeObjectURL(url);
  };

  return <div className="fixed inset-0 z-[70] bg-slate-950/45 flex items-center justify-center p-4" onMouseDown={onClose}>
    <div className="w-full max-w-6xl max-h-[88vh] bg-white rounded-2xl shadow-2xl flex flex-col" onMouseDown={e => e.stopPropagation()}>
      <div className="px-6 py-4 border-b flex items-center gap-3">
        <Activity className="w-5 h-5 text-[#1564c3]"/><div><h2 className="font-bold text-slate-900">DeepSeek Token 用量与功能成本台账</h2><p className="text-xs text-slate-500">管理员可见 · 按功能分类 · 密钥仅显示不可逆指纹</p></div>
        <select value={hours} onChange={e => setHours(Number(e.target.value))} className="ml-auto text-xs border rounded-lg px-2 py-2 bg-white">
          <option value={168}>最近7天</option><option value={720}>最近30天</option><option value={2160}>最近90天</option><option value={8760}>最近一年</option>
        </select>
        <button onClick={exportCsv} className="px-3 py-2 text-xs rounded-lg border hover:bg-slate-50">导出CSV</button>
        <button onClick={load} className="p-2 rounded-lg hover:bg-slate-100" title="刷新"><RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`}/></button>
        <button onClick={onClose} className="p-2 rounded-lg hover:bg-slate-100"><X className="w-5 h-5"/></button>
      </div>
      {data && <>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 p-5 bg-slate-50 border-b">
          {[['调用次数', data.summary.calls], ['输入 Token', data.summary.prompt_tokens], ['输出 Token', data.summary.completion_tokens], ['合计 Token', data.summary.total_tokens]].map(([label, value]) => <div key={String(label)} className="bg-white border rounded-xl p-3"><div className="text-xs text-slate-500">{label}</div><div className="text-xl font-bold text-slate-900 mt-1">{n(Number(value))}</div></div>)}
        </div>
        <div className="px-5 pt-5">
          <h3 className="text-sm font-bold text-slate-800 mb-2">各功能Token消耗</h3>
          <div className="overflow-x-auto border rounded-xl">
            <table className="w-full text-xs text-left"><thead className="bg-slate-50"><tr>{['功能','调用次数','输入Token','输出Token','合计Token','单次平均'].map(h => <th key={h} className="px-3 py-2">{h}</th>)}</tr></thead>
              <tbody>{data.by_feature.map(item => <tr key={item.feature} className="border-t"><td className="px-3 py-2 font-medium">{item.feature}</td><td className="px-3 py-2">{n(item.calls)}</td><td className="px-3 py-2">{n(item.prompt_tokens)}</td><td className="px-3 py-2">{n(item.completion_tokens)}</td><td className="px-3 py-2 font-bold">{n(item.total_tokens)}</td><td className="px-3 py-2">{n(Math.round(item.total_tokens / Math.max(1,item.calls)))}</td></tr>)}</tbody>
            </table>
          </div>
          <p className="text-[11px] text-slate-500 mt-2">Token数量来自DeepSeek API响应；金额结算以DeepSeek平台账单和发票为准。</p>
        </div>
        <div className="overflow-auto p-5">
          <table className="w-full text-xs text-left border-collapse">
            <thead className="sticky top-0 bg-white"><tr className="text-slate-500 border-b">{['时间','功能','模型','密钥指纹','输入','输出','合计','缓存命中','耗时'].map(h => <th key={h} className="px-2 py-2 whitespace-nowrap">{h}</th>)}</tr></thead>
            <tbody>{data.records.map(r => <tr key={r.id} className="border-b hover:bg-slate-50"><td className="px-2 py-2 whitespace-nowrap">{r.created_at}</td><td className="px-2 py-2 whitespace-nowrap">{r.feature}</td><td className="px-2 py-2 whitespace-nowrap">{r.model}</td><td className="px-2 py-2 font-mono">{r.key_fingerprint}</td><td className="px-2 py-2">{n(r.prompt_tokens)}</td><td className="px-2 py-2">{n(r.completion_tokens)}</td><td className="px-2 py-2 font-bold">{n(r.total_tokens)}</td><td className="px-2 py-2">{n(r.cache_hit_tokens)}</td><td className="px-2 py-2">{(r.duration_ms / 1000).toFixed(1)}s</td></tr>)}</tbody>
          </table>
          {!data.records.length && <div className="text-center text-slate-400 py-12">暂无记录。发起一次问答或材料审核后点击刷新。</div>}
        </div>
      </>}
    </div>
  </div>;
}
