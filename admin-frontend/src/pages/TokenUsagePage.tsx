import React, { useEffect, useState } from "react";
import { Activity, Download, Loader2, RefreshCw } from "lucide-react";
import { getDeepSeekUsage, type DeepSeekUsageResponse } from "../utils/api";

export default function TokenUsagePage() {
  const [hours, setHours] = useState(720);
  const [data, setData] = useState<DeepSeekUsageResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const n = (value: number) => value.toLocaleString("zh-CN");
  const load = async () => {
    setLoading(true); setError("");
    try { setData(await getDeepSeekUsage(hours)); }
    catch (err: any) { setError(err.message || "Token用量加载失败"); }
    finally { setLoading(false); }
  };
  useEffect(() => { void load(); }, [hours]);
  const exportCsv = () => {
    if (!data) return;
    const rows = [["时间","用户ID","功能","模型","输入Token","输出Token","合计Token","缓存命中","耗时毫秒","密钥指纹"], ...data.records.map(r => [r.created_at,r.user_id ?? "未归属",r.feature,r.model,r.prompt_tokens,r.completion_tokens,r.total_tokens,r.cache_hit_tokens,r.duration_ms,r.key_fingerprint])];
    const csv="\uFEFF"+rows.map(row=>row.map(v=>`"${String(v).replaceAll('"','""')}"`).join(",")).join("\r\n");
    const url=URL.createObjectURL(new Blob([csv],{type:"text/csv;charset=utf-8"}));
    const a=document.createElement("a"); a.href=url; a.download=`DeepSeek_Token台账_${new Date().toISOString().slice(0,10)}.csv`; a.click(); URL.revokeObjectURL(url);
  };
  return <div className="p-6 max-w-7xl mx-auto space-y-5">
    <div className="flex items-center justify-between"><div><h1 className="text-xl font-bold text-gray-800 flex items-center gap-2"><Activity className="w-5 h-5 text-[#1564c3]"/>Token用量监测</h1><p className="text-sm text-gray-500 mt-1">按功能、用户和调用流水核验DeepSeek API消耗</p></div><div className="flex gap-2"><select value={hours} onChange={e=>setHours(Number(e.target.value))} className="px-3 py-2 border rounded-lg text-sm bg-white"><option value={168}>最近7天</option><option value={720}>最近30天</option><option value={2160}>最近90天</option><option value={8760}>最近一年</option></select><button onClick={exportCsv} className="flex items-center gap-1.5 px-3 py-2 border rounded-lg text-sm bg-white"><Download className="w-4 h-4"/>导出CSV</button><button onClick={load} className="p-2 border rounded-lg bg-white"><RefreshCw className={`w-4 h-4 ${loading?'animate-spin':''}`}/></button></div></div>
    {error && <div className="p-3 bg-red-50 border border-red-200 text-red-700 rounded-lg">{error}</div>}
    {loading && !data ? <div className="h-48 flex items-center justify-center"><Loader2 className="animate-spin text-[#1564c3]"/></div> : data && <>
      <section className="bg-blue-50 border border-blue-200 rounded-xl overflow-hidden">
        <div className="px-4 py-3 border-b border-blue-200"><div className="font-bold text-sm text-blue-900">DeepSeek平台历史用量</div><div className="text-xs text-blue-700 mt-1">2026年6—8月，功能上线前的官方平台聚合数据；不归属到具体党员或具体功能。</div></div>
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3 p-4">
          {[["历史请求次数",data.historical.summary.calls],["历史Token",data.historical.summary.total_tokens],["历史消费金额",`¥${data.historical.summary.amount_cny.toFixed(2)}`],["发票金额",`¥${data.historical.summary.invoice_amount_cny.toFixed(2)}`],["尚待说明差额",`¥${data.historical.summary.unreconciled_amount_cny.toFixed(2)}`]].map(([label,value])=><div key={String(label)} className="bg-white border border-blue-100 rounded-lg p-3"><div className="text-xs text-slate-500">{label}</div><div className="text-lg font-bold text-slate-900 mt-1">{typeof value==='number'?n(value):value}</div></div>)}
        </div>
        <div className="px-4 pb-4 overflow-x-auto"><table className="w-full text-sm bg-white border rounded-lg"><thead className="bg-slate-50"><tr>{["账期","消费金额","API请求","Tokens","Flash请求/Token","Pro请求/Token","来源"].map(h=><th key={h} className="px-3 py-2 text-left text-xs text-slate-500">{h}</th>)}</tr></thead><tbody>{data.historical.months.map(month=>{const models=data.historical.models.filter(x=>x.period_start===month.period_start);const flash=models.find(x=>x.model==='deepseek-v4-flash');const pro=models.find(x=>x.model==='deepseek-v4-pro');return <tr key={month.period_start} className="border-t"><td className="px-3 py-2">{month.period_start.slice(0,7)}</td><td className="px-3 py-2">¥{month.amount_cny.toFixed(2)}</td><td className="px-3 py-2">{n(month.request_count)}</td><td className="px-3 py-2 font-bold">{n(month.total_tokens)}</td><td className="px-3 py-2 text-xs">{flash?n(flash.request_count):'—'} / {flash?n(flash.total_tokens):'—'}</td><td className="px-3 py-2 text-xs">{pro?n(pro.request_count):'—'} / {pro?n(pro.total_tokens):'—'}</td><td className="px-3 py-2 text-xs text-slate-500">DeepSeek平台</td></tr>})}</tbody></table></div>
      </section>
      <div className="grid grid-cols-4 gap-3">{[["调用次数",data.summary.calls],["输入Token",data.summary.prompt_tokens],["输出Token",data.summary.completion_tokens],["合计Token",data.summary.total_tokens]].map(([label,value])=><div key={String(label)} className="bg-white border rounded-xl p-4"><div className="text-sm text-gray-500">{label}</div><div className="text-2xl font-bold mt-1">{n(Number(value))}</div></div>)}</div>
      <section className="bg-white border rounded-xl overflow-hidden"><div className="px-4 py-3 border-b font-bold text-sm">按功能统计</div><table className="w-full text-sm"><thead className="bg-slate-50"><tr>{["功能","调用次数","输入Token","输出Token","合计Token","单次平均"].map(h=><th key={h} className="px-4 py-3 text-left text-xs text-slate-500">{h}</th>)}</tr></thead><tbody>{data.by_feature.map(x=><tr key={x.feature} className="border-t"><td className="px-4 py-3 font-medium">{x.feature}</td><td className="px-4 py-3">{n(x.calls)}</td><td className="px-4 py-3">{n(x.prompt_tokens)}</td><td className="px-4 py-3">{n(x.completion_tokens)}</td><td className="px-4 py-3 font-bold">{n(x.total_tokens)}</td><td className="px-4 py-3">{n(Math.round(x.total_tokens/Math.max(x.calls,1)))}</td></tr>)}</tbody></table></section>
      <section className="bg-white border rounded-xl overflow-hidden"><div className="px-4 py-3 border-b font-bold text-sm">按用户统计</div><table className="w-full text-sm"><thead className="bg-slate-50"><tr>{["学号/账号","姓名","调用次数","输入Token","输出Token","合计Token","最近使用"].map(h=><th key={h} className="px-4 py-3 text-left text-xs text-slate-500">{h}</th>)}</tr></thead><tbody>{data.by_user.map(x=><tr key={x.user_id ?? 'none'} className="border-t"><td className="px-4 py-3 font-mono text-xs">{x.student_id || '未归属'}</td><td className="px-4 py-3">{x.display_name}</td><td className="px-4 py-3">{n(x.calls)}</td><td className="px-4 py-3">{n(x.prompt_tokens)}</td><td className="px-4 py-3">{n(x.completion_tokens)}</td><td className="px-4 py-3 font-bold">{n(x.total_tokens)}</td><td className="px-4 py-3 text-xs text-gray-500">{x.last_used_at || '—'}</td></tr>)}</tbody></table></section>
      <p className="text-xs text-gray-500">Token来自DeepSeek API响应；历史上尚未记录用户ID的调用显示为“未归属”，不会分摊给个人。金额以平台账单和发票为准。</p>
    </>}
  </div>;
}
