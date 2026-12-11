import React, { useEffect, useRef, useState } from "react";
import { Message, Source, QuizQuestion } from "../types";
import ReactMarkdown from "react-markdown";
import { ExternalLink, BookOpen, Globe, Terminal, FileText, Compass, Sparkles, Zap, Brain, ChevronDown, ChevronUp } from "lucide-react";
import { motion, AnimatePresence } from "motion/react";
import Logo from "./Logo";
import QuizPanel from "./QuizPanel";
import { ChatModel } from "../types";

interface ChatBoxProps {
  activeSessionTitle: string;
  messages: Message[];
  isLoading: boolean;
  onSelectSuggestedPrompt: (prompt: string) => void;
  model: ChatModel;
  /** 当前流式回答的思考过程（reasoning_content），流结束后清空 */
  reasoningText?: string;
  /** 生成答题报告的回调 */
  onGenerateQuizReport?: (topic: string, questions: QuizQuestion[], userAnswers: { question_id: number; user_answer: string; is_correct: boolean }[]) => Promise<string>;
}

export default function ChatBox({
  activeSessionTitle,
  messages,
  isLoading,
  onSelectSuggestedPrompt,
  model,
  reasoningText = "",
  onGenerateQuizReport,
}: ChatBoxProps) {
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const scrollContainerRef = useRef<HTMLDivElement>(null);
  const isAtBottomRef = useRef(true);
  const prevLenRef = useRef(messages.length);
  const prevTitleRef = useRef(activeSessionTitle);
  const [showReasoning, setShowReasoning] = useState(true);
  const [showScrollBottom, setShowScrollBottom] = useState(false);

  // Detect user scroll position
  const handleScroll = () => {
    const c = scrollContainerRef.current;
    if (!c) return;
    const threshold = 120;
    const nearBottom = c.scrollHeight - c.scrollTop - c.clientHeight < threshold;
    isAtBottomRef.current = nearBottom;
    setShowScrollBottom(!nearBottom);
  };

  // Smart auto-scroll: only when user is near bottom
  useEffect(() => {
    const newLen = messages.length;
    const prevLen = prevLenRef.current;
    prevLenRef.current = newLen;

    // Session changed → force scroll to bottom
    if (prevTitleRef.current !== activeSessionTitle) {
      prevTitleRef.current = activeSessionTitle;
      isAtBottomRef.current = true;
      messagesEndRef.current?.scrollIntoView({ behavior: "auto" });
      return;
    }

    // New user message → force scroll to bottom
    if (newLen > prevLen) {
      const last = messages[newLen - 1];
      if (last?.role === "user") {
        isAtBottomRef.current = true;
      }
    }

    // Only auto-scroll if user is near bottom
    if (isAtBottomRef.current) {
      messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages, isLoading, activeSessionTitle]);

  const suggestedPrompts = [
    {
      title: "三会一课制度",
      desc: "具体包括哪些内容？",
      prompt: "请问党支部的\"三会一课\"制度具体包含哪些内容？如何规范开展？",
    },
    {
      title: "发展党员流程",
      desc: "从申请入党到转正需要几步？",
      prompt: "我想了解中国共产党发展党员的完整流程，从递交入党申请书到预备期满转为正式党员，每一步的具体要求和时间节点是什么？",
    },
    {
      title: "党史重要会议",
      desc: "历次党代会主要贡献？",
      prompt: "请梳理中国共产党历次全国代表大会的主要内容和历史意义，特别是二十大提出的新思想和新部署。",
    },
    {
      title: "党章学习要点",
      desc: "最新修订的重点内容？",
      prompt: "党的二十大通过的《中国共产党章程（修正案）》有哪些重要的修订内容？作为党员应当重点学习哪些条款？",
    },
  ];

  return (
    <div className="flex-1 flex flex-col bg-white overflow-hidden relative">
      {/* Top Session Title Bar */}
      <div className="h-16 border-b border-gray-200/80 px-6 flex items-center justify-between bg-white/95 backdrop-blur z-10 shadow-sm/40">
        <div className="flex items-center gap-3 min-w-0">
          <div className="h-2.5 w-2.5 rounded-full bg-[#1564c3] animate-pulse flex-shrink-0"></div>
          <h2 className="text-sm font-semibold text-gray-800 truncate">
            {activeSessionTitle || "红帆·智学党建智能问答工作台"}
          </h2>
        </div>
        <div className="flex items-center gap-2">
          <span className={`flex items-center gap-1 text-[10px] font-semibold tracking-wider px-2 py-1 rounded-lg uppercase border ${
            model === "deepseek-v4-pro"
              ? "bg-amber-50 text-amber-700 border-amber-200/60"
              : "bg-[#1564c3]/10 text-[#1564c3] border-[#1564c3]/20"
          }`}>
            {model === "deepseek-v4-pro" ? <Brain className="w-3 h-3" /> : <Zap className="w-3 h-3" />}
            {model === "deepseek-v4-pro" ? "深度思考 V4 Pro" : "快速思考 V4 Flash"}
          </span>
        </div>
      </div>

      {/* Main Conversation Stream */}
      <div ref={scrollContainerRef} onScroll={handleScroll} className="flex-1 overflow-y-auto p-6 space-y-6">
        {messages.length === 0 ? (
          /* Premium Visual Greeting Cards */
          <div className="max-w-3xl mx-auto py-12 flex flex-col items-center justify-center space-y-8">
            <motion.div
              initial={{ scale: 0.95, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              transition={{ duration: 0.4 }}
              className="text-center space-y-3"
            >
              <div className="flex justify-center mb-2">
                <Logo showText={false} className="w-16 h-16 scale-125" />
              </div>
              <h1 className="text-2xl font-bold tracking-tight text-gray-800 font-sans">
                欢迎来到红帆·智学党建问答系统
              </h1>
              <p className="text-sm text-gray-500 max-w-lg leading-relaxed">
                结合中央财经大学党建学习资源与大语言模型技术，
                为您提供党建知识、党史学习、组织生活、发展流程等方面的智能问答服务。
              </p>
            </motion.div>

            {/* Suggested Prompts Cards - Bento Grid Style */}
            <div className="w-full grid grid-cols-1 md:grid-cols-2 gap-4 pt-4">
              {suggestedPrompts.map((item, index) => (
                <motion.button
                  key={index}
                  initial={{ opacity: 0, y: 15 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: index * 0.1, duration: 0.3 }}
                  onClick={() => onSelectSuggestedPrompt(item.prompt)}
                  className="group text-left p-4 rounded-2xl bg-[#F9FAFB] border border-slate-200/80 hover:border-[#1564c3]/50 hover:bg-[#1564c3]/5 hover:shadow-xs transition-all duration-300 flex flex-col justify-between cursor-pointer"
                >
                  <div className="space-y-1">
                    <span className="text-[11px] font-bold text-[#1564c3] tracking-wider uppercase">
                      {item.title}
                    </span>
                    <h3 className="text-sm font-semibold text-slate-800 group-hover:text-[#1564c3]">
                      {item.desc}
                    </h3>
                  </div>
                  <p className="text-xs text-slate-400 mt-2 line-clamp-2 leading-relaxed">
                    {item.prompt}
                  </p>
                </motion.button>
              ))}
            </div>
          </div>
        ) : (
          /* Messages list stream */
          <div className="max-w-3xl mx-auto space-y-10">
            {messages.map((msg, index) => {
              const isUser = msg.role === "user";
              return (
                <div
                  key={msg.id || index}
                  className={`flex ${isUser ? "justify-end" : "justify-start"}`}
                >
                  {isUser ? (
                    /* User Message - Clean Grey, slate-800 text */
                    <div className="flex flex-col items-end">
                      <div className="max-w-[80%] bg-[#F3F4F6] px-5 py-3 rounded-2xl rounded-tr-none text-sm text-slate-800 leading-relaxed shadow-xs">
                        {/* Attachments if any */}
                        {msg.meta?.file_ids && msg.meta.file_ids.length > 0 && (
                          <div className="flex flex-wrap gap-2 mb-2">
                            {msg.meta.file_ids.map((fileId, fIdx) => (
                              <div
                                key={fIdx}
                                className="flex items-center gap-1.5 px-2 py-1 bg-white border border-slate-200 rounded-full text-[10px] text-slate-600 font-medium"
                              >
                                <FileText className="w-3 h-3 text-red-500" />
                                <span className="font-semibold truncate max-w-[120px]">
                                  {fileId}
                                </span>
                              </div>
                            ))}
                          </div>
                        )}
                        <div className="markdown-body text-sm leading-relaxed text-slate-800">
                          <ReactMarkdown>{msg.content}</ReactMarkdown>
                        </div>
                      </div>
                    </div>
                  ) : (
                    /* AI Message with CUFE blue branding */
                    <div className="flex flex-col items-start w-full">
                      <div className="flex gap-4 w-full">
                        <div className="w-8 h-8 rounded-lg bg-[#1564c3] flex-shrink-0 flex items-center justify-center text-white text-[10px] font-bold shadow-xs">
                          党
                        </div>
                        <div className="flex-1 space-y-4">
                          {/* 思考过程（reasoning_content）：仅最后一条 AI 消息且正在流式时展示 */}
                          {isLoading && index === messages.length - 1 && reasoningText && (
                            <div className="bg-slate-50 border border-slate-200/80 rounded-xl overflow-hidden">
                              <button
                                onClick={() => setShowReasoning((v) => !v)}
                                className="w-full flex items-center gap-2 px-3 py-2 text-xs font-semibold text-slate-500 hover:bg-slate-100 transition-colors"
                              >
                                <Brain className="w-3.5 h-3.5 text-amber-500" />
                                <span>正在思考中...</span>
                                <span className="text-[10px] text-slate-400 font-normal">
                                  （思考过程，正式回答稍后输出）
                                </span>
                                <span className="ml-auto">
                                  {showReasoning ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                                </span>
                              </button>
                              <AnimatePresence>
                                {showReasoning && (
                                  <motion.div
                                    initial={{ height: 0, opacity: 0 }}
                                    animate={{ height: "auto", opacity: 1 }}
                                    exit={{ height: 0, opacity: 0 }}
                                    transition={{ duration: 0.2 }}
                                    className="overflow-hidden"
                                  >
                                    <div className="px-3 pb-3 pt-1 text-xs text-slate-500 leading-relaxed whitespace-pre-wrap max-h-60 overflow-y-auto border-t border-slate-200/60">
                                      {reasoningText}
                                      <span className="inline-block w-1.5 h-3 bg-amber-400 ml-0.5 animate-pulse align-middle" />
                                    </div>
                                  </motion.div>
                                )}
                              </AnimatePresence>
                            </div>
                          )}
                          <div className="text-sm text-slate-800 leading-relaxed prose max-w-none prose-p:my-1 prose-headings:text-slate-900 prose-headings:font-bold prose-headings:mt-3 prose-headings:mb-1 prose-headings:text-base prose-strong:text-[#1564c3] prose-ol:list-decimal prose-ul:list-disc prose-li:my-0.5">
                            <ReactMarkdown>{msg.content}</ReactMarkdown>
                          </div>

                          {/* 自测题面板：当 meta.quiz 存在且有题目时渲染 */}
                          {msg.meta?.quiz && msg.meta.quiz.questions && msg.meta.quiz.questions.length > 0 && (
                            <QuizPanel
                              quiz={msg.meta.quiz}
                              onGenerateReport={async (questions, userAnswers) => {
                                if (onGenerateQuizReport) {
                                  return await onGenerateQuizReport(msg.meta.quiz!.topic, questions, userAnswers);
                                }
                                return "报告生成功能未启用";
                              }}
                            />
                          )}

                          {/* Refined Source Cards */}
                          {msg.meta?.sources && msg.meta.sources.length > 0 && (
                            <div className="bg-[#F9FAFB] border border-slate-200 rounded-xl p-4">
                              <p className="text-[10px] font-bold text-slate-400 uppercase tracking-widest mb-3">引用来源 (Sources)</p>
                              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                                {msg.meta.sources.map((src, sIdx) => {
                                  const sourceName = src.source || "file";
                                  const isIma = sourceName.toLowerCase() === "ima";
                                  const isObsidian = sourceName.toLowerCase() === "obsidian";
                                  const isWeb = sourceName.toLowerCase() === "web";
                                  // 判断链接是否可点击打开
                                  const rawUrl = src.url || "";
                                  const isObsidianProtocol = rawUrl.startsWith("obsidian://");
                                  const canOpen = rawUrl && !isObsidianProtocol && rawUrl !== "#";
                                  // 显示用的 URL 文本
                                  const displayUrl = isObsidianProtocol
                                    ? `本地笔记 · ${decodeURIComponent(rawUrl.replace("obsidian://", "")).slice(0, 40)}`
                                    : rawUrl || "党建知识库";
                                  // 可点击用 <a>，否则用 <div>
                                  const Tag = canOpen ? "a" : "div";
                                  const tagProps = canOpen
                                    ? { href: rawUrl, target: "_blank", rel: "noopener noreferrer" }
                                    : {};
                                  return (
                                    <Tag
                                      key={sIdx}
                                      {...tagProps}
                                      className={`flex flex-col bg-white border border-slate-100 p-3 rounded-lg shadow-xs transition-all group ${
                                        canOpen
                                          ? "hover:border-[#bfd8f7] cursor-pointer"
                                          : "cursor-default opacity-90"
                                      }`}
                                    >
                                      <span
                                        className={`inline-block px-1.5 py-0.5 rounded text-[9px] font-bold w-fit mb-2 uppercase ${
                                          isIma
                                            ? "bg-[#1564c3]/10 text-[#1564c3]"
                                            : isObsidian
                                            ? "bg-amber-100 text-amber-700 border border-amber-200"
                                            : isWeb
                                            ? "bg-emerald-100 text-emerald-700 border border-emerald-200"
                                            : "bg-slate-100 text-slate-500"
                                        }`}
                                      >
                                        {sourceName}
                                      </span>
                                      <p className="text-xs font-semibold text-slate-700 truncate">
                                        {src.title}
                                      </p>
                                      <span className="text-[9px] text-slate-400 truncate mt-1 block">
                                        {displayUrl}
                                      </span>
                                    </Tag>
                                  );
                                })}
                              </div>
                            </div>
                          )}
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              );
            })}

            {/* Streaming Typing Loading Indicator */}
            {isLoading && (
              <div className="flex justify-start">
                <div className="flex gap-4 w-full">
                  <div className="w-8 h-8 rounded-lg bg-[#1564c3] flex-shrink-0 flex items-center justify-center text-white text-[10px] font-bold shadow-xs animate-pulse">
                    党
                  </div>
                  <div className="bg-[#F9FAFB] border border-slate-200 rounded-2xl px-4 py-3 flex items-center gap-2 text-xs font-semibold text-[#1564c3] shadow-xs">
                    <Sparkles className="w-3.5 h-3.5 text-[#1564c3] animate-spin-slow" />
                    <span>{reasoningText || "Agent 正在规划任务..."}</span>
                    {!reasoningText && (
                      <div className="flex gap-1 items-center ml-2">
                        <span className="w-1.5 h-1.5 bg-[#1564c3] rounded-full animate-bounce" style={{ animationDelay: "0ms" }}></span>
                        <span className="w-1.5 h-1.5 bg-[#1564c3] rounded-full animate-bounce" style={{ animationDelay: "150ms" }}></span>
                        <span className="w-1.5 h-1.5 bg-[#1564c3] rounded-full animate-bounce" style={{ animationDelay: "300ms" }}></span>
                      </div>
                    )}
                  </div>
                </div>
              </div>
            )}

            {/* Bottom Anchor target for auto scroll */}
            <div ref={messagesEndRef} />
          </div>
        )}
      </div>

      {/* Scroll to bottom button */}
      {showScrollBottom && (
        <button
          onClick={() => {
            isAtBottomRef.current = true;
            messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
          }}
          className="absolute bottom-6 left-1/2 -translate-x-1/2 z-20 w-10 h-10 rounded-full bg-white border border-slate-200 shadow-lg flex items-center justify-center text-slate-500 hover:text-[#1564c3] hover:border-[#1564c3]/40 transition-all"
        >
          <ChevronDown className="w-5 h-5" />
        </button>
      )}
    </div>
  );
}
