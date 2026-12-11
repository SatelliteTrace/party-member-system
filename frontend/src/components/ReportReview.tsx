import React, { useState, useRef } from "react";
import { motion, AnimatePresence } from "motion/react";
import {
  X, Upload, FileText, CheckCircle2, AlertTriangle, XCircle,
  Loader2, Calendar, BookOpen, Search, ChevronDown, ChevronRight,
  ClipboardCheck, Lightbulb, ExternalLink, FileCheck, Download, Trash2, FileUp
} from "lucide-react";

interface ReviewResult {
  status: string;
  filename?: string;
  success?: boolean;
  error?: string;
  report_text_preview?: string;
  transcript?: string;
  ocr_warnings?: string[];
  extracted?: {
    document_type?: string;
    report_date: string;
    date_raw: string;
    theory_points: string[];
    has_date: boolean;
    source?: "local_text" | "deepseek_flash_vision" | "paddleocr";
  };
  retrieval?: {
    total_chunks: number;
    sources: Array<{ source: string; title: string; url: string | null }>;
  };
  review?: {
    audit?: {
      version: string;
      model: string;
      thinking: string;
      document_type: string;
      complete: boolean;
      reviewed_at?: string;
      incomplete_steps: string[];
      rejected_count: number;
    };
    confirmed_findings?: Array<{ id: string }>;
    pending_findings?: Array<{ id: string }>;
    optional_suggestions?: Array<{ id: string }>;
    overall: string;
    overall_reason: string;
    checks: Array<{
      name: string;
      status: string;
      detail: string;
      issues?: string[];
      coverage?: string;
      name_only_points?: string[];
      covered_points?: string[];
      missing_important?: string[];
    }>;
    suggestions?: string[];
    _raw_response?: string;
  };
}

const MAX_BATCH_FILES = 100;
const MAX_FILE_SIZE_BYTES = 20 * 1024 * 1024;
const UPLOAD_CONCURRENCY = 3;

interface ReportReviewProps {
  onClose: () => void;
}

const STATUS_CONFIG = {
  "待人工复核": {
    color: "text-amber-600", bg: "bg-amber-50", border: "border-amber-200",
    icon: AlertTriangle, iconColor: "text-amber-500", label: "待人工复核",
  },
  "通过": {
    color: "text-green-600",
    bg: "bg-green-50",
    border: "border-green-200",
    icon: CheckCircle2,
    iconColor: "text-green-500",
    label: "通过",
  },
  "建议修改": {
    color: "text-amber-600",
    bg: "bg-amber-50",
    border: "border-amber-200",
    icon: AlertTriangle,
    iconColor: "text-amber-500",
    label: "建议修改",
  },
  "需修改": {
    color: "text-amber-600", bg: "bg-amber-50", border: "border-amber-200",
    icon: AlertTriangle, iconColor: "text-amber-500", label: "需修改",
  },
  "审核未完成": {
    color: "text-gray-600", bg: "bg-gray-50", border: "border-gray-200",
    icon: AlertTriangle, iconColor: "text-gray-500", label: "审核未完成",
  },
  "不通过": {
    color: "text-red-600",
    bg: "bg-red-50",
    border: "border-red-200",
    icon: XCircle,
    iconColor: "text-red-500",
    label: "不通过",
  },
};

function getStatusConfig(status: string) {
  return STATUS_CONFIG[status as keyof typeof STATUS_CONFIG] || STATUS_CONFIG["建议修改"];
}

function extractionLabel(source?: string): string {
  return source === "paddleocr" ? "PaddleOCR 文档识别"
    : source === "deepseek_flash_vision" ? "DeepSeek Flash 视觉识别"
    : source === "local_text" ? "本地文本提取" : "来源未记录（不能据此认定本地提取）";
}

function dateLabel(result: ReviewResult): string {
  return result.extracted?.has_date
    ? (result.extracted.date_raw || result.extracted.report_date)
    : result.review?.audit ? "未确定统一落款日期（见分区核查）" : "未提取到日期";
}

/** 把审核结果导出为可读的文本报告 */
function exportResultAsText(result: ReviewResult): string {
  const lines: string[] = [];
  lines.push("========== 党建材料审核报告 ==========");
  lines.push(`文件名: ${result.filename || "未知"}`);
  if (result.review?.audit?.reviewed_at) lines.push(`审核时间: ${result.review.audit.reviewed_at}`);
  lines.push(`导出时间: ${new Date().toLocaleString("zh-CN")}`);
  lines.push("");

  if (result.status === "error" || result.success === false) {
    lines.push(`审核状态: 失败`);
    lines.push(`错误信息: ${result.error || "未知错误"}`);
    return lines.join("\n");
  }

  // 提取信息
  if (result.extracted) {
    lines.push("---------- 提取信息 ----------");
    lines.push(`材料日期: ${dateLabel(result)}`);
    lines.push(`文件识别: ${extractionLabel(result.extracted.source)}`);
    if (result.review?.audit) {
      const audit = result.review.audit;
      lines.push(`材料类型: ${audit.document_type}`);
      lines.push(`审核范围: 20项理论完整性、事实表述、时间流程及文字表达`);
    }
    lines.push(`理论要点数: ${result.extracted.theory_points?.length || 0}`);
    if (result.extracted.theory_points && result.extracted.theory_points.length > 0) {
      lines.push(`理论要点: ${result.extracted.theory_points.join("、")}`);
    }
    lines.push("");
  }

  // 审核结论
  if (result.review) {
    lines.push("---------- 审核结论 ----------");
    lines.push(`总体结论: ${result.review.overall}`);
    lines.push(`结论说明: ${result.review.overall_reason}`);
    lines.push("");

    // 分项审核
    if (result.review.checks && result.review.checks.length > 0) {
      lines.push("---------- 分任务核查详情 ----------");
      result.review.checks.forEach((check, i) => {
        lines.push(`\n【${i + 1}】${check.name} — ${check.status}`);
        if (check.detail) lines.push(`  说明: ${check.detail}`);
        if (check.issues && check.issues.length > 0) {
          lines.push(`  问题:`);
          check.issues.forEach((iss, j) => lines.push(`    ${j + 1}. ${iss}`));
        }
        if (check.covered_points && check.covered_points.length > 0) {
          lines.push(`  已涉及: ${check.covered_points.join("、")}`);
        }
        if (check.name_only_points && check.name_only_points.length > 0) {
          lines.push(`  仅点名（不扣分）: ${check.name_only_points.join("、")}`);
        }
        if (check.missing_important && check.missing_important.length > 0) {
          lines.push(`  缺失: ${check.missing_important.join("、")}`);
        }
      });
      lines.push("");
    }

  }

  if (result.ocr_warnings?.length) lines.push("---------- 文字识别说明 ----------", result.ocr_warnings[0]);
  lines.push("=====================================");
  return lines.join("\n");
}

function sanitizeDownloadFilename(filename: string): string {
  return filename.replace(/[<>:"/\\|?*\x00-\x1F]/g, "_").replace(/[. ]+$/, "");
}

/** 下载文本文件；延迟释放 Blob，避免部分浏览器在真正开始下载前就失去资源。 */
function downloadTextFile(filename: string, content: string) {
  const blob = new Blob(["\uFEFF", content], { type: "text/plain;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = sanitizeDownloadFilename(filename);
  a.style.display = "none";
  document.body.appendChild(a);
  a.click();
  window.setTimeout(() => {
    a.remove();
    URL.revokeObjectURL(url);
  }, 60_000);
}

/** 单个审核结果卡片 */
function ReviewResultCard({ result, index }: { result: ReviewResult; index: number }) {
  const [expandedChecks, setExpandedChecks] = useState<Set<number>>(new Set([0]));
  const [showPreview, setShowPreview] = useState(false);

  const toggleCheck = (i: number) => {
    setExpandedChecks((prev) => {
      const next = new Set(prev);
      if (next.has(i)) next.delete(i);
      else next.add(i);
      return next;
    });
  };

  const handleExport = () => {
    const text = exportResultAsText(result);
    const safeName = (result.filename || `报告${index + 1}`).replace(/\.[^.]+$/, "");
    downloadTextFile(`审核报告_${safeName}.txt`, text);
  };

  // 错误结果
  if (result.status === "error" || result.success === false) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-xl p-4">
        <div className="flex items-center gap-3 mb-2">
          <XCircle className="w-5 h-5 text-red-500 flex-shrink-0" />
          <span className="text-sm font-semibold text-red-700 flex-1 truncate">
            {result.filename || `文件 ${index + 1}`}
          </span>
          <span className="text-xs text-red-400">审核失败</span>
          <button
            onClick={handleExport}
            className="px-2.5 py-1 text-xs font-medium text-red-600 bg-white hover:bg-red-100 rounded-lg border border-red-200 transition-colors flex items-center gap-1 flex-shrink-0"
            title="导出错误报告"
          >
            <Download className="w-3 h-3" />
            导出
          </button>
        </div>
        <p className="text-xs text-red-500 ml-8">{result.error}</p>
      </div>
    );
  }

  const overallConfig = result.review?.overall ? getStatusConfig(result.review.overall) : null;

  return (
    <div className="bg-white border border-gray-200 rounded-xl overflow-hidden">
      {/* 文件名 + 结论 + 导出 */}
      <div className={`${overallConfig?.bg || "bg-gray-50"} ${overallConfig?.border || "border-gray-200"} border-b px-4 py-3 flex items-center gap-3`}>
        {overallConfig && <overallConfig.icon className={`w-5 h-5 ${overallConfig.iconColor} flex-shrink-0`} />}
        <div className="flex-1 min-w-0">
          <p className="text-sm font-semibold text-gray-700 truncate">{result.filename}</p>
          {result.review && (
            <p className={`text-xs font-medium ${overallConfig?.color}`}>
              {result.review.overall}
            </p>
          )}
        </div>
        <button
          onClick={handleExport}
          className="px-2.5 py-1 text-xs font-medium text-[#1564c3] bg-white hover:bg-[#1564c3]/5 rounded-lg border border-[#1564c3]/20 transition-colors flex items-center gap-1 flex-shrink-0"
          title="导出此文件的审核报告"
        >
          <Download className="w-3 h-3" />
          导出
        </button>
      </div>

      <div className="p-4 space-y-3">
        {!!result.ocr_warnings?.length && (
          <div className="border border-amber-200 bg-amber-50 rounded-lg p-3 text-sm">
            <p className="font-medium">文字识别说明</p>
            {result.ocr_warnings.map((warning, i) => <p key={i} className="mt-1">{warning}</p>)}
          </div>
        )}
        {result.review?.audit && (
          <div className="border border-gray-200 bg-gray-50 rounded-lg p-3 text-xs text-gray-700 space-y-1">
            <p className="font-medium">{result.review.audit.document_type}</p>
            <p>按20项理论标准、事实表述和时间流程完成审核。</p>
          </div>
        )}
        {/* 提取信息 */}
        {result.extracted && (
          <div className="grid grid-cols-2 gap-2 text-xs">
            <div className="bg-gray-50 rounded-lg p-2">
              <span className="text-gray-400">日期: </span>
              <span className="font-medium text-gray-700">
                {dateLabel(result)}
              </span>
            </div>
            <div className="bg-gray-50 rounded-lg p-2 col-span-2">
              <span className="text-gray-400">文件识别: </span>
              <span className="font-medium text-gray-700">
                {extractionLabel(result.extracted.source)}
              </span>
            </div>
            <div className="bg-gray-50 rounded-lg p-2">
              <span className="text-gray-400">理论要点: </span>
              <span className="font-medium text-gray-700">{result.extracted.theory_points?.length || 0} 个</span>
            </div>
          </div>
        )}

        {/* 核查项（折叠） */}
        {result.review?.checks && result.review.checks.length > 0 && (
          <div className="space-y-1.5">
            {result.review.checks.map((check, i) => {
              const cfg = getStatusConfig(check.status);
              const isExpanded = expandedChecks.has(i);
              return (
                <div key={i} className={`border ${cfg.border} rounded-lg overflow-hidden`}>
                  <button
                    onClick={() => toggleCheck(i)}
                    className="w-full flex items-center gap-2 p-2.5 hover:bg-gray-50 transition-colors text-left"
                  >
                    <cfg.icon className={`w-4 h-4 ${cfg.iconColor} flex-shrink-0`} />
                    <span className="text-xs font-medium text-gray-700 flex-1 truncate">{check.name}</span>
                    <span className={`text-[10px] px-1.5 py-0.5 rounded ${cfg.bg} ${cfg.color} flex-shrink-0`}>{check.status}</span>
                    {isExpanded ? <ChevronDown className="w-3 h-3 text-gray-400" /> : <ChevronRight className="w-3 h-3 text-gray-400" />}
                  </button>
                  <AnimatePresence>
                    {isExpanded && (
                      <motion.div
                        initial={{ height: 0, opacity: 0 }}
                        animate={{ height: "auto", opacity: 1 }}
                        exit={{ height: 0, opacity: 0 }}
                        className="overflow-hidden"
                      >
                        <div className="px-2.5 pb-2.5 pt-0 space-y-2 border-t border-gray-100">
                          {check.detail && (
                            <p className="text-xs text-gray-600 leading-relaxed whitespace-pre-wrap pt-2">{check.detail}</p>
                          )}
                          {check.issues && check.issues.length > 0 && (
                            <ul className="space-y-0.5">
                              {check.issues.map((iss, j) => (
                                <li key={j} className="text-xs text-gray-600 flex items-start gap-1">
                                  <span className="text-amber-500">•</span>
                                  <span>{iss}</span>
                                </li>
                              ))}
                            </ul>
                          )}
                          {check.missing_important && check.missing_important.length > 0 && (
                            <div className="flex flex-wrap gap-1">
                              {check.missing_important.map((pt, j) => (
                                <span key={j} className="text-[10px] bg-red-50 text-red-600 px-1.5 py-0.5 rounded border border-red-100">{pt}</span>
                              ))}
                            </div>
                          )}
                          {check.name_only_points && check.name_only_points.length > 0 && (
                            <div className="flex flex-wrap gap-1">
                              {check.name_only_points.map((pt, j) => (
                                <span key={j} className="text-[10px] bg-blue-50 text-blue-600 px-1.5 py-0.5 rounded border border-blue-100">
                                  仅点名：{pt}
                                </span>
                              ))}
                            </div>
                          )}
                        </div>
                      </motion.div>
                    )}
                  </AnimatePresence>
                </div>
              );
            })}
          </div>
        )}

        {result.transcript && (
          <details className="text-xs text-gray-600">
            <summary className="cursor-pointer">查看全文文字稿（标题、正文、落款）</summary>
            <button className="my-2 text-blue-600" onClick={() => downloadTextFile("全文文字稿_" + (result.filename || "材料") + ".txt", result.transcript!)}>导出全文文字稿</button>
            <pre className="whitespace-pre-wrap max-h-72 overflow-y-auto">{result.transcript}</pre>
          </details>
        )}
        {/* 原文预览 */}
        {result.report_text_preview && (
          <div>
            <button
              onClick={() => setShowPreview(!showPreview)}
              className="text-xs text-gray-400 hover:text-gray-600 transition-colors"
            >
              {showPreview ? "收起原文" : "查看原文预览"}
            </button>
            {showPreview && (
              <p className="text-xs text-gray-500 mt-1.5 leading-relaxed whitespace-pre-wrap max-h-32 overflow-y-auto bg-gray-50 p-2 rounded">
                {result.report_text_preview}
              </p>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

export default function ReportReview({ onClose }: ReportReviewProps) {
  const [files, setFiles] = useState<File[]>([]);
  const [isReviewing, setIsReviewing] = useState(false);
  const [completedCount, setCompletedCount] = useState(0);
  const [activeFileNames, setActiveFileNames] = useState<string[]>([]);
  const [results, setResults] = useState<ReviewResult[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const getAuthHeaders = () => {
    const token = localStorage.getItem("access_token");
    return token ? { Authorization: `Bearer ${token}` } : {};
  };

  const validateFile = (file: File): boolean => {
    const ext = file.name.split(".").pop()?.toLowerCase();
    return !!ext && ["pdf", "docx", "doc", "txt", "md", "png", "jpg", "jpeg", "webp", "gif"].includes(ext);
  };

  const addFiles = (newFiles: FileList | File[] | null) => {
    if (!newFiles) return;
    const valid: File[] = [];
    const invalid: string[] = [];
    const oversized: string[] = [];
    Array.from(newFiles).forEach((f) => {
      if (f.size > MAX_FILE_SIZE_BYTES) {
        oversized.push(f.name);
      } else if (validateFile(f)) {
        valid.push(f);
      } else {
        invalid.push(f.name);
      }
    });
    const errors: string[] = [];
    if (invalid.length > 0) errors.push(`格式不支持：${invalid.join(", ")}`);
    if (oversized.length > 0) errors.push(`超过20MB：${oversized.join(", ")}`);
    if (valid.length > 0) {
      // 去重（按文件名+大小）
      const existing = new Set(files.map((f) => `${f.name}_${f.size}`));
      const toAdd = valid.filter((f) => !existing.has(`${f.name}_${f.size}`));
      const merged = [...files, ...toAdd];
      if (merged.length > MAX_BATCH_FILES) {
        errors.push(`单批最多选择 ${MAX_BATCH_FILES} 个文件，超出部分未加入`);
      }
      setFiles(merged.slice(0, MAX_BATCH_FILES));
      setError(errors.length > 0 ? errors.join("；") : null);
      setResults([]);
    } else {
      setError(errors.length > 0 ? errors.join("；") : null);
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    addFiles(e.dataTransfer.files);
  };

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
  };

  const removeFile = (index: number) => {
    setFiles((prev) => prev.filter((_, i) => i !== index));
  };

  const handleReview = async () => {
    if (files.length === 0) return;
    setIsReviewing(true);
    setError(null);
    setResults([]);
    setCompletedCount(0);

    // 浏览器只保持少量并行请求，既缩短整批耗时，也避免瞬间打满后端。
    const collected: Array<ReviewResult | undefined> = new Array(files.length);
    let nextIndex = 0;
    let completed = 0;

    const reviewOne = async (file: File): Promise<ReviewResult> => {
      for (let attempt = 0; attempt < 3; attempt++) {
        const formData = new FormData();
        formData.append("file", file);

        const res = await fetch("/api/review/report", {
          method: "POST",
          headers: getAuthHeaders(),
          body: formData,
        });

        if (res.status === 429 && attempt < 2) {
          const retryAfter = Number(res.headers.get("Retry-After") || "15");
          await new Promise((resolve) => setTimeout(resolve, retryAfter * 1000));
          continue;
        }
        if (!res.ok) {
          const errData = await res.json().catch(() => ({}));
          throw new Error(errData.detail || `服务器返回 ${res.status}`);
        }

        const data: ReviewResult = await res.json();
        data.filename = file.name;
        return data;
      }
      throw new Error("服务器繁忙，多次排队后仍未能开始审核");
    };

    const worker = async () => {
      while (nextIndex < files.length) {
        const index = nextIndex++;
        const file = files[index];
        setActiveFileNames((prev) => [...prev, file.name]);
        try {
          collected[index] = await reviewOne(file);
        } catch (err) {
          collected[index] = {
            filename: file.name,
            status: "error",
            success: false,
            error: err instanceof Error ? err.message : "审核请求失败",
          };
        } finally {
          completed += 1;
          setCompletedCount(completed);
          setActiveFileNames((prev) => prev.filter((name) => name !== file.name));
          setResults(collected.filter((item): item is ReviewResult => item !== undefined));
        }
      }
    };

    const workerCount = Math.min(UPLOAD_CONCURRENCY, files.length);
    await Promise.all(Array.from({ length: workerCount }, () => worker()));
    setIsReviewing(false);
    setActiveFileNames([]);
  };

  const handleExportAll = () => {
    if (results.length === 0) return;
    // 合并成一个文件，避免浏览器将 50–100 次自动下载判定为垃圾下载。
    const content = results
      .map((result, index) => `========== ${index + 1}. ${result.filename || "未命名文件"} ==========\n\n${exportResultAsText(result)}`)
      .join("\n\n\n");
    downloadTextFile(`党建材料批量审核汇总_${results.length}篇.txt`, content);
  };

  const resetReview = () => {
    setFiles([]);
    setResults([]);
    setError(null);
    setCompletedCount(0);
    setActiveFileNames([]);
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  };

  const hasResults = results.length > 0;
  const successCount = results.filter((r) => r.success !== false && r.status !== "error").length;
  const failCount = results.length - successCount;

  return (
    <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
      <motion.div
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        exit={{ opacity: 0, scale: 0.95 }}
        className="bg-white rounded-2xl shadow-2xl w-full max-w-4xl max-h-[92vh] flex flex-col overflow-hidden"
      >
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-100 bg-gradient-to-r from-[#1564c3]/5 to-transparent">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-[#1564c3]/10 flex items-center justify-center">
              <ClipboardCheck className="w-5 h-5 text-[#1564c3]" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-gray-800">党建材料审核</h2>
              <p className="text-xs text-gray-500">分文种审核 · 原文证据复核 · 一键导出报告</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-lg hover:bg-gray-100 text-gray-400 hover:text-gray-600 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto px-6 py-5">
          {/* Upload Section */}
          {!hasResults && !isReviewing && (
            <div className="space-y-5">
              {/* Intro */}
              <div className="bg-[#1564c3]/5 border border-[#1564c3]/10 rounded-xl p-4">
                <h3 className="text-sm font-semibold text-[#1564c3] mb-2 flex items-center gap-2">
                  <FileCheck className="w-4 h-4" />
                  审核流程
                </h3>
                <ol className="text-xs text-gray-600 space-y-1.5 ml-6 list-decimal">
                  <li>上传申请书、志愿书或思想汇报（Word / PDF / TXT）</li>
                  <li>自动解析全文，提取汇报日期与党建理论关键点</li>
                  <li>检索 IMA 知识库 + 12371.cn / people.com.cn 权威资料</li>
                  <li>按文种分区核查理论、引文事实和时间；OCR疑点、可选写作建议独立列示</li>
                  <li>输出结构化审核结果，支持一键导出报告</li>
                </ol>
              </div>

              {/* Upload Area */}
              <div
                onDrop={handleDrop}
                onDragOver={handleDragOver}
                onDragLeave={handleDragLeave}
                onClick={() => fileInputRef.current?.click()}
                className={`border-2 border-dashed rounded-2xl p-10 text-center cursor-pointer transition-all ${
                  isDragging
                    ? "border-[#1564c3] bg-[#1564c3]/5 scale-[1.01]"
                    : "border-gray-300 hover:border-[#1564c3]/50 hover:bg-gray-50"
                }`}
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".pdf,.docx,.doc,.txt,.md,.png,.jpg,.jpeg,.webp,.gif"
                  multiple
                  className="hidden"
                  onChange={(e) => addFiles(e.target.files)}
                />
                <div className="flex flex-col items-center gap-3">
                  <div className={`w-14 h-14 rounded-full flex items-center justify-center ${
                    files.length > 0 ? "bg-green-100" : "bg-[#1564c3]/10"
                  }`}>
                    {files.length > 0 ? (
                      <FileCheck className="w-7 h-7 text-green-600" />
                    ) : (
                      <Upload className="w-7 h-7 text-[#1564c3]" />
                    )}
                  </div>
                  <div>
                    <p className="text-sm font-semibold text-gray-600">
                      {files.length > 0 ? `已选择 ${files.length} 个文件，点击继续添加` : "点击或拖拽上传党建材料"}
                    </p>
                    <p className="text-xs text-gray-400 mt-1">
                      支持 PDF / Word / TXT 格式，单个不超过20MB（最多100个）
                    </p>
                  </div>
                </div>
              </div>

              {/* File List */}
              {files.length > 0 && (
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <p className="text-xs font-semibold text-gray-500">待审核文件（{files.length}）</p>
                    <button
                      onClick={() => setFiles([])}
                      className="text-xs text-gray-400 hover:text-red-500 transition-colors"
                    >
                      全部清除
                    </button>
                  </div>
                  {files.map((f, i) => (
                    <div key={i} className="flex items-center gap-3 bg-gray-50 border border-gray-200 rounded-lg p-2.5">
                      <FileText className="w-4 h-4 text-red-400 flex-shrink-0" />
                      <span className="text-sm text-gray-700 flex-1 truncate">{f.name}</span>
                      <span className="text-xs text-gray-400 flex-shrink-0">{(f.size / 1024).toFixed(1)} KB</span>
                      <button
                        onClick={() => removeFile(i)}
                        className="p-1 text-gray-300 hover:text-red-500 transition-colors flex-shrink-0"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  ))}
                </div>
              )}

              {error && (
                <div className="bg-red-50 border border-red-200 rounded-lg p-3 flex items-center gap-2 text-sm text-red-600">
                  <AlertTriangle className="w-4 h-4 flex-shrink-0" />
                  {error}
                </div>
              )}
            </div>
          )}

          {/* Reviewing Progress */}
          {isReviewing && (
            <div className="flex flex-col items-center justify-center py-16">
              <div className="relative">
                <Loader2 className="w-12 h-12 text-[#1564c3] animate-spin" />
              </div>
              <p className="text-sm font-semibold text-gray-700 mt-4">
                已完成 {completedCount} / {files.length} 个文件
              </p>
              {activeFileNames.length > 0 && (
                <p className="text-xs text-gray-500 mt-1 text-center max-w-md">
                  正在并行处理：{activeFileNames.join("、")}
                </p>
              )}
              {results.length > 0 && (
                <p className="text-xs text-green-600 mt-2">
                  已生成 {results.length} 份结果
                </p>
              )}
              <div className="mt-6 space-y-2 text-xs text-gray-500 w-full max-w-md">
                <div className="flex items-center gap-2">
                  <div className="w-2 h-2 rounded-full bg-[#1564c3] animate-pulse" />
                  <span>解析文件内容，提取汇报日期与理论要点</span>
                </div>
                <div className="flex items-center gap-2">
                  <div className="w-2 h-2 rounded-full bg-[#1564c3]/50 animate-pulse" style={{ animationDelay: "0.3s" }} />
                  <span>检索 IMA 知识库与权威网页资料</span>
                </div>
                <div className="flex items-center gap-2">
                  <div className="w-2 h-2 rounded-full bg-[#1564c3]/30 animate-pulse" style={{ animationDelay: "0.6s" }} />
                  <span>执行分任务审核与证据复核，生成结构化结果</span>
                </div>
              </div>
              <p className="text-xs text-gray-400 mt-6">
                最多3篇并行上传；全部完成后可一次导出汇总报告
              </p>

              {/* 实时已完成结果 */}
              {results.length > 0 && (
                <div className="w-full mt-6 space-y-3">
                  {results.map((result, i) => (
                    <ReviewResultCard key={i} result={result} index={i} />
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Review Results */}
          {hasResults && !isReviewing && (
            <div className="space-y-4">
              {/* Summary */}
              <div className="bg-[#1564c3]/5 border border-[#1564c3]/10 rounded-xl p-4 flex items-center justify-between">
                <div>
                  <p className="text-sm font-semibold text-gray-700">
                    审核完成：共 {results.length} 个文件
                  </p>
                  <p className="text-xs text-gray-500 mt-0.5">
                    成功 {successCount} 个 · 失败 {failCount} 个
                  </p>
                </div>
                <button
                  onClick={handleExportAll}
                  className="px-4 py-2 text-sm font-medium text-white bg-[#1564c3] hover:bg-[#0d4a9e] rounded-lg transition-colors flex items-center gap-2"
                >
                  <Download className="w-4 h-4" />
                    导出汇总
                </button>
              </div>

              {/* Individual Results */}
              {results.map((result, i) => (
                <ReviewResultCard key={i} result={result} index={i} />
              ))}
            </div>
          )}
        </div>

        {/* Footer Actions */}
        <div className="px-6 py-4 border-t border-gray-100 flex items-center justify-between gap-3 bg-gray-50/50">
          {hasResults ? (
            <>
              <button
                onClick={resetReview}
                className="px-4 py-2 text-sm font-medium text-gray-600 hover:text-gray-800 hover:bg-gray-100 rounded-lg transition-colors flex items-center gap-2"
              >
                <FileUp className="w-4 h-4" />
                审核新文件
              </button>
              <button
                onClick={onClose}
                className="px-5 py-2 text-sm font-medium text-white bg-[#1564c3] hover:bg-[#0d4a9e] rounded-lg transition-colors"
              >
                完成
              </button>
            </>
          ) : (
            <>
              <button
                onClick={onClose}
                className="px-4 py-2 text-sm font-medium text-gray-600 hover:text-gray-800 hover:bg-gray-100 rounded-lg transition-colors"
              >
                取消
              </button>
              <button
                onClick={handleReview}
                disabled={files.length === 0 || isReviewing}
                className="px-5 py-2 text-sm font-medium text-white bg-[#1564c3] hover:bg-[#0d4a9e] rounded-lg transition-colors disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2"
              >
                {isReviewing ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    审核中...
                  </>
                ) : (
                  <>
                    <ClipboardCheck className="w-4 h-4" />
                    开始审核（{files.length} 个文件，最多3篇并行）
                  </>
                )}
              </button>
            </>
          )}
        </div>
      </motion.div>
    </div>
  );
}
