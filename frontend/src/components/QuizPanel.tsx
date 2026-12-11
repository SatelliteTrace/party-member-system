/**
 * QuizPanel - 自测题交互式答题组件
 *
 * 功能：
 * - 展示选择题（四选一）
 * - 点击选项后立即显示对错 + 解析 + 引用来源
 * - 全部答完后显示正确率 + 下载报告按钮
 * - 内嵌到对话记录中
 */
import React, { useState, useMemo } from "react";
import { motion, AnimatePresence } from "motion/react";
import {
  CheckCircle2, XCircle, BookOpen, ExternalLink, Download, Award,
  RefreshCw, ChevronRight, Loader2, AlertCircle, ListChecks,
} from "lucide-react";
import type { QuizData, QuizQuestion } from "../types";
import ReactMarkdown from "react-markdown";

interface QuizPanelProps {
  quiz: QuizData;
  /** 生成报告的回调（返回 Markdown 字符串） */
  onGenerateReport?: (questions: QuizQuestion[], userAnswers: UserAnswer[]) => Promise<string>;
}

interface UserAnswer {
  question_id: number;
  user_answer: string;
  is_correct: boolean;
}

export default function QuizPanel({ quiz, onGenerateReport }: QuizPanelProps) {
  const [currentIdx, setCurrentIdx] = useState(0);
  const [answers, setAnswers] = useState<UserAnswer[]>([]);
  const [selectedOption, setSelectedOption] = useState<string | null>(null);
  const [showResult, setShowResult] = useState(false);
  const [finished, setFinished] = useState(false);
  const [reportMd, setReportMd] = useState<string | null>(null);
  const [generatingReport, setGeneratingReport] = useState(false);

  const questions = quiz.questions || [];
  const total = questions.length;
  const currentQ = questions[currentIdx];

  // 正确率统计
  const stats = useMemo(() => {
    const correct = answers.filter((a) => a.is_correct).length;
    const answered = answers.length;
    return {
      correct,
      answered,
      accuracy: answered > 0 ? (correct / answered) * 100 : 0,
    };
  }, [answers]);

  // 错误状态
  if (quiz.error) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-xl p-4 my-3">
        <div className="flex items-center gap-2 text-red-700">
          <AlertCircle className="w-4 h-4" />
          <span className="text-sm font-medium">自测题生成失败</span>
        </div>
        <p className="text-xs text-red-600 mt-1.5">{quiz.error}</p>
      </div>
    );
  }

  if (total === 0) {
    return (
      <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 my-3">
        <div className="flex items-center gap-2 text-amber-700">
          <AlertCircle className="w-4 h-4" />
          <span className="text-sm font-medium">未生成题目</span>
        </div>
        <p className="text-xs text-amber-600 mt-1.5">请尝试换个主题或增加题数</p>
      </div>
    );
  }

  // 选择选项
  const handleSelect = (letter: string) => {
    if (showResult) return; // 已答过这题
    setSelectedOption(letter);
    const isCorrect = letter === currentQ.answer;
    const newAnswer: UserAnswer = {
      question_id: currentQ.id,
      user_answer: letter,
      is_correct: isCorrect,
    };
    setAnswers([...answers, newAnswer]);
    setShowResult(true);
  };

  // 下一题
  const handleNext = () => {
    if (currentIdx < total - 1) {
      setCurrentIdx(currentIdx + 1);
      setSelectedOption(null);
      setShowResult(false);
    } else {
      // 全部答完
      setFinished(true);
      // 自动生成报告
      if (onGenerateReport) {
        setGeneratingReport(true);
        onGenerateReport(questions, [...answers])
          .then((md) => setReportMd(md))
          .catch((e) => console.error("报告生成失败:", e))
          .finally(() => setGeneratingReport(false));
      }
    }
  };

  // 重新开始
  const handleRestart = () => {
    setCurrentIdx(0);
    setAnswers([]);
    setSelectedOption(null);
    setShowResult(false);
    setFinished(false);
    setReportMd(null);
  };

  // 下载报告
  const handleDownloadReport = () => {
    if (!reportMd) return;
    const blob = new Blob(["\ufeff" + reportMd], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `党建自测报告_${quiz.topic}_${new Date().toISOString().slice(0, 10)}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  // ===== 结果页面 =====
  if (finished) {
    const accuracy = stats.accuracy;
    const grade = accuracy >= 80 ? "优秀" : accuracy >= 60 ? "良好" : "需努力";
    const gradeColor = accuracy >= 80 ? "text-emerald-600" : accuracy >= 60 ? "text-amber-600" : "text-red-600";
    const gradeBg = accuracy >= 80 ? "bg-emerald-50 border-emerald-200" : accuracy >= 60 ? "bg-amber-50 border-amber-200" : "bg-red-50 border-red-200";

    return (
      <div className="bg-white border border-slate-200 rounded-2xl shadow-sm my-3 overflow-hidden">
        {/* 头部 */}
        <div className={`px-5 py-4 border-b ${gradeBg}`}>
          <div className="flex items-center gap-3">
            <Award className={`w-7 h-7 ${gradeColor}`} />
            <div>
              <h3 className="text-base font-bold text-gray-800">自测完成 · {quiz.topic}</h3>
              <p className="text-xs text-gray-500 mt-0.5">{total} 道题 · 用时已记录</p>
            </div>
          </div>
        </div>

        {/* 成绩展示 */}
        <div className="p-6 text-center">
          <motion.div
            initial={{ scale: 0.8, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            transition={{ duration: 0.4 }}
            className="inline-block"
          >
            <div className={`text-5xl font-black ${gradeColor}`}>{accuracy.toFixed(0)}</div>
            <div className="text-sm text-gray-400 mt-1">分（正确率）</div>
          </motion.div>

          <div className="flex items-center justify-center gap-6 mt-6">
            <div className="text-center">
              <div className="text-2xl font-bold text-emerald-600">{stats.correct}</div>
              <div className="text-[10px] text-gray-400 uppercase tracking-wider">正确</div>
            </div>
            <div className="w-px h-10 bg-slate-200" />
            <div className="text-center">
              <div className="text-2xl font-bold text-red-500">{total - stats.correct}</div>
              <div className="text-[10px] text-gray-400 uppercase tracking-wider">错误</div>
            </div>
            <div className="w-px h-10 bg-slate-200" />
            <div className="text-center">
              <div className={`text-2xl font-bold ${gradeColor}`}>{grade}</div>
              <div className="text-[10px] text-gray-400 uppercase tracking-wider">评级</div>
            </div>
          </div>

          {/* 操作按钮 */}
          <div className="flex items-center justify-center gap-3 mt-6">
            <button
              onClick={handleDownloadReport}
              disabled={!reportMd || generatingReport}
              className="flex items-center gap-1.5 px-4 py-2 text-sm font-medium text-white bg-[#1564c3] hover:bg-[#0d4a9e] rounded-lg disabled:opacity-50 transition-colors"
            >
              {generatingReport ? <Loader2 className="w-4 h-4 animate-spin" /> : <Download className="w-4 h-4" />}
              {generatingReport ? "生成中..." : "下载答题报告"}
            </button>
            <button
              onClick={handleRestart}
              className="flex items-center gap-1.5 px-4 py-2 text-sm font-medium text-slate-600 bg-white hover:bg-slate-50 border border-slate-200 rounded-lg transition-colors"
            >
              <RefreshCw className="w-4 h-4" />
              再测一次
            </button>
          </div>
        </div>

        {/* 答题回顾 */}
        <div className="border-t border-slate-100 px-5 py-4 bg-slate-50/50">
          <h4 className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-3 flex items-center gap-1.5">
            <ListChecks className="w-3.5 h-3.5" />
            答题回顾
          </h4>
          <div className="space-y-2">
            {questions.map((q, i) => {
              const ans = answers.find((a) => a.question_id === q.id);
              const isCorrect = ans?.is_correct;
              return (
                <div key={q.id} className="flex items-start gap-2 text-xs">
                  <span className={`mt-0.5 ${isCorrect ? "text-emerald-500" : "text-red-500"}`}>
                    {isCorrect ? <CheckCircle2 className="w-3.5 h-3.5" /> : <XCircle className="w-3.5 h-3.5" />}
                  </span>
                  <div className="flex-1 min-w-0">
                    <span className="text-slate-600">第{i + 1}题：</span>
                    <span className="text-slate-500 truncate">{q.question}</span>
                    <span className="ml-2 text-slate-400">
                      你的答案：{ans?.user_answer || "未答"} / 正确：{q.answer}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    );
  }

  // ===== 答题中 =====
  return (
    <div className="bg-white border border-slate-200 rounded-2xl shadow-sm my-3 overflow-hidden">
      {/* 头部 - 进度条 */}
      <div className="px-5 py-3 border-b border-slate-100 bg-gradient-to-r from-[#1564c3]/5 to-transparent">
        <div className="flex items-center justify-between mb-2">
          <div className="flex items-center gap-2">
            <BookOpen className="w-4 h-4 text-[#1564c3]" />
            <span className="text-sm font-bold text-gray-800">自测题 · {quiz.topic}</span>
          </div>
          <span className="text-xs text-gray-400">
            第 {currentIdx + 1} / {total} 题
          </span>
        </div>
        {/* 进度条 */}
        <div className="w-full h-1.5 bg-slate-100 rounded-full overflow-hidden">
          <motion.div
            className="h-full bg-[#1564c3]"
            initial={{ width: 0 }}
            animate={{ width: `${((currentIdx + (showResult ? 1 : 0)) / total) * 100}%` }}
            transition={{ duration: 0.3 }}
          />
        </div>
        {/* 实时成绩 */}
        {answers.length > 0 && (
          <div className="flex items-center gap-3 mt-2 text-[10px] text-gray-400">
            <span>已答 {answers.length} 题</span>
            <span className="text-emerald-500">✓ {stats.correct}</span>
            <span className="text-red-400">✗ {stats.answered - stats.correct}</span>
          </div>
        )}
      </div>

      {/* 题目内容 */}
      <div className="p-5">
        <AnimatePresence mode="wait">
          <motion.div
            key={currentIdx}
            initial={{ opacity: 0, x: 20 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: -20 }}
            transition={{ duration: 0.2 }}
          >
            {/* 题干 */}
            <div className="mb-4">
              <div className="flex items-start gap-2">
                <span className="flex-shrink-0 w-6 h-6 rounded-full bg-[#1564c3] text-white text-xs font-bold flex items-center justify-center mt-0.5">
                  {currentIdx + 1}
                </span>
                <p className="text-sm text-gray-800 leading-relaxed font-medium">
                  {currentQ?.question}
                </p>
              </div>
            </div>

            {/* 选项 */}
            <div className="space-y-2">
              {currentQ?.options.map((opt, i) => {
                const letter = String.fromCharCode(65 + i); // A B C D
                const isSelected = selectedOption === letter;
                const isCorrect = letter === currentQ.answer;
                const showCorrect = showResult && isCorrect;
                const showWrong = showResult && isSelected && !isCorrect;

                let bgClass = "bg-slate-50 hover:bg-slate-100 border-slate-200";
                let textClass = "text-slate-700";
                let iconEl = null;

                if (showCorrect) {
                  bgClass = "bg-emerald-50 border-emerald-300";
                  textClass = "text-emerald-800";
                  iconEl = <CheckCircle2 className="w-4 h-4 text-emerald-500" />;
                } else if (showWrong) {
                  bgClass = "bg-red-50 border-red-300";
                  textClass = "text-red-800";
                  iconEl = <XCircle className="w-4 h-4 text-red-500" />;
                } else if (showResult) {
                  // 答题后其他选项变灰
                  bgClass = "bg-slate-50 border-slate-200 opacity-60";
                }

                return (
                  <button
                    key={i}
                    onClick={() => handleSelect(letter)}
                    disabled={showResult}
                    className={`w-full flex items-center gap-3 px-4 py-3 rounded-xl border text-sm text-left transition-all ${bgClass} ${!showResult ? "cursor-pointer" : "cursor-default"}`}
                  >
                    <span className={`flex-shrink-0 w-6 h-6 rounded-full border-2 flex items-center justify-center text-xs font-bold ${
                      showCorrect ? "border-emerald-500 bg-emerald-500 text-white" :
                      showWrong ? "border-red-500 bg-red-500 text-white" :
                      "border-slate-300 text-slate-500"
                    }`}>
                      {letter}
                    </span>
                    <span className={`flex-1 ${textClass}`}>{opt.replace(/^[ABCD][.、\s]+/, "")}</span>
                    {iconEl}
                  </button>
                );
              })}
            </div>

            {/* 答题反馈 */}
            <AnimatePresence>
              {showResult && (
                <motion.div
                  initial={{ opacity: 0, height: 0 }}
                  animate={{ opacity: 1, height: "auto" }}
                  exit={{ opacity: 0, height: 0 }}
                  transition={{ duration: 0.2 }}
                  className="overflow-hidden"
                >
                  <div className={`mt-4 p-4 rounded-xl border ${
                    selectedOption === currentQ.answer
                      ? "bg-emerald-50 border-emerald-200"
                      : "bg-red-50 border-red-200"
                  }`}>
                    {/* 对错标识 */}
                    <div className="flex items-center gap-2 mb-2">
                      {selectedOption === currentQ.answer ? (
                        <>
                          <CheckCircle2 className="w-5 h-5 text-emerald-500" />
                          <span className="text-sm font-bold text-emerald-700">回答正确！</span>
                        </>
                      ) : (
                        <>
                          <XCircle className="w-5 h-5 text-red-500" />
                          <span className="text-sm font-bold text-red-700">
                            回答错误 · 正确答案是 {currentQ.answer}
                          </span>
                        </>
                      )}
                    </div>

                    {/* 解析 */}
                    {currentQ.explanation && (
                      <div className="text-xs text-gray-600 leading-relaxed mt-2">
                        <span className="font-bold text-gray-700">解析：</span>
                        {currentQ.explanation}
                      </div>
                    )}

                    {/* 引用来源 */}
                    {currentQ.sources && currentQ.sources.length > 0 && (
                      <div className="mt-3 pt-3 border-t border-slate-200/60">
                        <p className="text-[10px] font-bold text-slate-400 uppercase tracking-wider mb-1.5">
                          📚 引用来源
                        </p>
                        <div className="space-y-1">
                          {currentQ.sources.map((src, si) => {
                            const canOpen = src.url && src.url !== "#" && !src.url.startsWith("obsidian://");
                            return (
                              <div key={si} className="flex items-center gap-1.5 text-xs">
                                <BookOpen className="w-3 h-3 text-slate-400 flex-shrink-0" />
                                {canOpen ? (
                                  <a
                                    href={src.url}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    className="text-[#1564c3] hover:underline truncate flex items-center gap-1"
                                  >
                                    {src.title || src.url}
                                    <ExternalLink className="w-2.5 h-2.5" />
                                  </a>
                                ) : (
                                  <span className="text-slate-500 truncate">{src.title || "本地知识库"}</span>
                                )}
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    )}
                  </div>

                  {/* 下一题按钮 */}
                  <div className="flex justify-end mt-3">
                    <button
                      onClick={handleNext}
                      className="flex items-center gap-1.5 px-5 py-2 text-sm font-medium text-white bg-[#1564c3] hover:bg-[#0d4a9e] rounded-lg transition-colors"
                    >
                      {currentIdx < total - 1 ? "下一题" : "查看结果"}
                      <ChevronRight className="w-4 h-4" />
                    </button>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </motion.div>
        </AnimatePresence>
      </div>

      {/* 底部来源汇总 */}
      {quiz.sources && quiz.sources.length > 0 && !showResult && currentIdx === 0 && (
        <div className="px-5 py-2 border-t border-slate-100 bg-slate-50/50">
          <p className="text-[10px] text-slate-400">
            📚 本次出题基于 {quiz.sources.length} 条知识来源（知识库 + 网页搜索）
          </p>
        </div>
      )}
    </div>
  );
}
