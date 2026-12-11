import React, { useEffect, useRef, useState } from "react";
import { Paperclip, Send, Globe, Database, X, RefreshCw, FileText, Zap, Brain, FolderOpen } from "lucide-react";
import { FileAttachment, ChatModel } from "../types";

interface InputAreaProps {
  onSendMessage: (text: string, options: { knowledgeEnabled: boolean; searchEnabled: boolean; files: FileAttachment[]; model: ChatModel }) => void;
  isLoading: boolean;
  model: ChatModel;
  onModelChange: (model: ChatModel) => void;
}

export default function InputArea({ onSendMessage, isLoading, model, onModelChange }: InputAreaProps) {
  const [text, setText] = useState("");
  const [knowledgeEnabled, setKnowledgeEnabled] = useState(true);
  const [searchEnabled, setSearchEnabled] = useState(false);
  const [attachedFiles, setAttachedFiles] = useState<FileAttachment[]>([]);
  const [isUploading, setIsUploading] = useState(false);
  const [isDragging, setIsDragging] = useState(false);
  // 已上传文件列表（从服务器加载，可重新附加）
  const [uploadedHistory, setUploadedHistory] = useState<FileAttachment[]>([]);
  const [showHistory, setShowHistory] = useState(false);

  const fileInputRef = useRef<HTMLInputElement>(null);

  // 加载已上传文件列表
  const loadUploadedHistory = async () => {
    const token = localStorage.getItem("access_token");
    const headers: Record<string, string> = {};
    if (token) headers["Authorization"] = `Bearer ${token}`;
    try {
      const res = await fetch("/api/upload/files", { headers });
      if (res.ok) {
        const data = await res.json();
        setUploadedHistory(data);
      }
    } catch (e) {
      console.error("加载已上传文件失败", e);
    }
  };

  // 组件挂载时加载一次
  useEffect(() => {
    loadUploadedHistory();
  }, []);

  // Handle Form Submission
  const handleSubmit = (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!text.trim() && attachedFiles.length === 0) return;
    if (isLoading || isUploading) return;

    onSendMessage(text, {
      knowledgeEnabled,
      searchEnabled,
      files: attachedFiles,
      model,
    });

    // Reset input fields (但不清除已上传历史)
    setText("");
    setAttachedFiles([]);
  };

  // Listen to Keydown (Enter to send, Shift+Enter to newline)
  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  // Upload File API Call
  const handleFileUpload = async (file: File) => {
    setIsUploading(true);
    const formData = new FormData();
    formData.append("file", file);

    const token = localStorage.getItem("access_token");
    const headers: Record<string, string> = {};
    if (token) headers["Authorization"] = `Bearer ${token}`;

    try {
      const res = await fetch("/api/upload/file", {
        method: "POST",
        headers,
        body: formData,
      });

      if (!res.ok) throw new Error("上传失败");

      const fileData: FileAttachment = await res.json();
      setAttachedFiles((prev) => {
        // 避免重复附加同一文件
        if (prev.some((f) => f.id === fileData.id)) return prev;
        return [...prev, fileData];
      });
      // 刷新已上传历史
      loadUploadedHistory();
    } catch (err) {
      console.error("上传错误", err);
      alert("文件上传失败，请重新尝试。限制在20MB以内。");
    } finally {
      setIsUploading(false);
    }
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (files && files.length > 0) {
      handleFileUpload(files[0]);
    }
    // 关键修复：重置 input value，否则选同一文件时 onChange 不触发
    e.target.value = "";
  };

  // Drag & Drop Handlers
  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    const files = e.dataTransfer.files;
    if (files && files.length > 0) {
      handleFileUpload(files[0]);
    }
  };

  const removeAttachment = (indexToRemove: number) => {
    setAttachedFiles((prev) => prev.filter((_, idx) => idx !== indexToRemove));
  };

  // 从历史列表附加文件
  const attachFromHistory = (file: FileAttachment) => {
    setAttachedFiles((prev) => {
      if (prev.some((f) => f.id === file.id)) return prev;
      return [...prev, file];
    });
  };

  return (
    <div className="p-8 bg-gradient-to-t from-white via-white to-transparent">
      <div className="max-w-3xl mx-auto relative bg-[#F9FAFB] border border-slate-200 rounded-3xl p-4 shadow-xl">

        {/* Toggles and Parameters toolbar at the top of input box */}
        <div className="flex flex-wrap gap-3 mb-3 px-2 items-center">
          <label className="flex items-center gap-2 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={knowledgeEnabled}
              onChange={() => setKnowledgeEnabled(!knowledgeEnabled)}
              className="w-4 h-4 rounded text-[#1564c3] border-slate-300 focus:ring-0 focus:ring-offset-0 cursor-pointer"
              id="toggle-knowledge"
            />
            <span className="text-[11px] font-bold text-slate-500">开启知识库</span>
          </label>
          <label className="flex items-center gap-2 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={searchEnabled}
              onChange={() => setSearchEnabled(!searchEnabled)}
              className="w-4 h-4 rounded text-[#1564c3] border-slate-300 focus:ring-0 focus:ring-offset-0 cursor-pointer"
              id="toggle-web-search"
            />
            <span className="text-[11px] font-bold text-slate-500">联网搜索</span>
          </label>

          {/* 模型切换：快速思考 / 深度思考 */}
          <div className="ml-auto flex items-center gap-1 bg-slate-100 rounded-lg p-0.5">
            <button
              type="button"
              onClick={() => onModelChange("deepseek-v4-flash")}
              className={`flex items-center gap-1 px-2.5 py-1 rounded-md text-[11px] font-bold transition-all ${
                model === "deepseek-v4-flash"
                  ? "bg-white text-[#1564c3] shadow-sm"
                  : "text-slate-400 hover:text-slate-600"
              }`}
              title="DeepSeek V4 Flash，新一代快速思考模型，兼顾速度与推理"
            >
              <Zap className="w-3 h-3" />
              快速思考
            </button>
            <button
              type="button"
              onClick={() => onModelChange("deepseek-v4-pro")}
              className={`flex items-center gap-1 px-2.5 py-1 rounded-md text-[11px] font-bold transition-all ${
                model === "deepseek-v4-pro"
                  ? "bg-white text-amber-600 shadow-sm"
                  : "text-slate-400 hover:text-slate-600"
              }`}
              title="DeepSeek V4 Pro，新一代深度思考模型，强推理能力"
            >
              <Brain className="w-3 h-3" />
              深度思考
            </button>
          </div>
        </div>

        {/* Input Wrapper with drag & drop highlight */}
        <form
          onSubmit={handleSubmit}
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
          className="relative"
        >
          {/* Draggable hover prompt */}
          {isDragging && (
            <div className="absolute inset-0 bg-[#1564c3]/5 backdrop-blur-xs rounded-2xl flex items-center justify-center gap-2 text-[#1564c3] font-semibold z-10 pointer-events-none border-2 border-dashed border-[#1564c3]/30">
              <Paperclip className="w-5 h-5 animate-bounce" />
              <span>松开鼠标以上传附件</span>
            </div>
          )}

          {/* Core Input row with Paperclip, Textarea and Send button */}
          <div className="flex items-end gap-3 px-2 pb-2">
            {/* Paperclip upload button */}
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={isLoading || isUploading}
              className="p-2 text-slate-400 hover:text-[#1564c3] bg-white border border-slate-200 rounded-full shadow-xs transition-all cursor-pointer disabled:opacity-50"
              title="上传党建学习资料/文件附件"
              id="btn-upload-file"
            >
              <Paperclip className="w-5 h-5" />
            </button>

            {/* 已上传文件历史按钮 */}
            {uploadedHistory.length > 0 && (
              <button
                type="button"
                onClick={() => setShowHistory(!showHistory)}
                disabled={isLoading || isUploading}
                className="p-2 text-slate-400 hover:text-[#1564c3] bg-white border border-slate-200 rounded-full shadow-xs transition-all cursor-pointer disabled:opacity-50"
                title={`查看已上传的 ${uploadedHistory.length} 个文件`}
              >
                <FolderOpen className="w-5 h-5" />
              </button>
            )}

            <input
              type="file"
              ref={fileInputRef}
              onChange={handleFileChange}
              className="hidden"
              accept=".pdf,.doc,.docx,.xls,.xlsx,.txt,.csv,.json"
            />

            {/* Core Text Inputarea */}
            <textarea
              value={text}
              onChange={(e) => setText(e.target.value)}
              onKeyDown={handleKeyDown}
              disabled={isLoading}
              rows={1}
              placeholder={
                isLoading
                  ? "正在分析并生成回答中，请稍候..."
                  : "输入关于党建知识或党史学习的问题..."
              }
              className="flex-1 bg-transparent border-none focus:outline-hidden focus:ring-0 text-sm py-2 resize-none max-h-32 placeholder-slate-400 leading-relaxed overflow-y-auto"
            />

            {/* Action Send Button */}
            <button
              type="submit"
              disabled={isLoading || isUploading || (!text.trim() && attachedFiles.length === 0)}
              className="p-3 bg-[#1564c3] text-white rounded-2xl shadow-lg hover:shadow-[#1564c3]/20 hover:bg-[#0d4a9e] disabled:opacity-40 disabled:hover:bg-[#1564c3] transition-all cursor-pointer active:scale-95"
              id="btn-send-message"
            >
              <Send className="w-4 h-4" />
            </button>
          </div>

          {/* 已上传文件历史面板 */}
          {showHistory && uploadedHistory.length > 0 && (
            <div className="mb-2 mx-2 p-2 bg-white border border-slate-200 rounded-xl max-h-40 overflow-y-auto">
              <div className="text-[10px] font-bold text-slate-400 mb-1.5 px-1">已上传文件（点击重新附加）</div>
              <div className="space-y-1">
                {uploadedHistory.map((file) => {
                  const isAttached = attachedFiles.some((f) => f.id === file.id);
                  return (
                    <button
                      key={file.id}
                      type="button"
                      onClick={() => attachFromHistory(file)}
                      disabled={isAttached}
                      className={`w-full flex items-center gap-2 px-2 py-1.5 rounded-lg text-[10px] transition-colors ${
                        isAttached
                          ? "bg-emerald-50 text-emerald-600 cursor-default"
                          : "hover:bg-slate-50 text-slate-600"
                      }`}
                    >
                      <FileText className="w-3 h-3 text-red-500 flex-shrink-0" />
                      <span className="truncate flex-1 text-left font-medium">{file.original_name}</span>
                      <span className="text-[9px] text-slate-400 flex-shrink-0">
                        {file.size < 1024 ? `${file.size}B` : file.size < 1024 * 1024 ? `${(file.size / 1024).toFixed(1)}KB` : `${(file.size / 1024 / 1024).toFixed(1)}MB`}
                      </span>
                      {isAttached ? (
                        <span className="text-[9px] text-emerald-500 font-bold flex-shrink-0">已附加</span>
                      ) : (
                        <span className="text-[9px] text-[#1564c3] font-bold flex-shrink-0">+附加</span>
                      )}
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {/* Upload spinner */}
          {isUploading && (
            <div className="flex items-center gap-2 px-2 py-1 text-[10px] text-[#1564c3] font-semibold">
              <RefreshCw className="w-3 h-3 animate-spin" />
              <span>正在上传文件...</span>
            </div>
          )}

          {/* Attached Files Badges deck */}
          {attachedFiles.length > 0 && (
            <div className="flex flex-wrap gap-2 mt-2 px-2">
              {attachedFiles.map((file, idx) => {
                const displaySize = typeof file.size === "number"
                  ? file.size < 1024
                    ? `${file.size} B`
                    : file.size < 1024 * 1024
                    ? `${(file.size / 1024).toFixed(1)} KB`
                    : `${(file.size / (1024 * 1024)).toFixed(1)} MB`
                  : file.size;

                return (
                  <div
                    key={idx}
                    className="flex items-center gap-2 px-2.5 py-1 bg-white border border-slate-200 rounded-full text-[10px] text-slate-600 shadow-xs"
                  >
                    <FileText className="w-3 h-3 text-red-500" />
                    <span className="truncate max-w-[150px] font-medium">{file.original_name}</span>
                    <span className="text-[9px] text-slate-400">({displaySize})</span>
                    <button
                      type="button"
                      onClick={() => removeAttachment(idx)}
                      className="text-slate-400 hover:text-red-500 font-bold transition-colors cursor-pointer"
                    >
                      ×
                    </button>
                  </div>
                );
              })}
            </div>
          )}
        </form>
      </div>

      <p className="text-center text-[10px] text-slate-400 mt-4 leading-relaxed font-medium">
        会扬·红帆党建智能问答系统 · 会计学院专硕第一党支部
      </p>
    </div>
  );
}
