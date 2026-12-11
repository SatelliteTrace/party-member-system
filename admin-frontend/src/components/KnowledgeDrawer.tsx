import React, { useState } from "react";
import { X, ExternalLink, HelpCircle } from "lucide-react";
import { motion, AnimatePresence } from "motion/react";

interface KnowledgeDrawerProps {
  open: boolean;
  onClose: () => void;
  query: string;
}

export default function KnowledgeDrawer({ open, onClose, query }: KnowledgeDrawerProps) {
  // 构建问答系统 URL，带预设问题
  const qaUrl = `/?preset=${encodeURIComponent(query + " 填写规范和要求")}`;

  return (
    <AnimatePresence>
      {open && (
        <>
          {/* 遮罩 */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 bg-black/30 z-40"
          />

          {/* 抽屉 */}
          <motion.div
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ type: "spring", stiffness: 300, damping: 30 }}
            className="fixed right-0 top-0 bottom-0 w-[500px] bg-white shadow-2xl z-50 flex flex-col"
          >
            {/* 头部 */}
            <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <HelpCircle className="w-5 h-5 text-[#1564c3]" />
                <div>
                  <h3 className="text-sm font-bold text-gray-800">知识库问答</h3>
                  <p className="text-[10px] text-gray-400">嵌入自党建问答系统</p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <a
                  href={qaUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="p-2 text-gray-400 hover:text-[#1564c3] rounded-lg hover:bg-slate-50"
                  title="在新标签页打开"
                >
                  <ExternalLink className="w-4 h-4" />
                </a>
                <button
                  onClick={onClose}
                  className="p-2 text-gray-400 hover:text-gray-600 rounded-lg hover:bg-slate-50"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>
            </div>

            {/* iframe 嵌入问答系统 */}
            <div className="flex-1 overflow-hidden">
              <iframe
                src={qaUrl}
                className="w-full h-full border-0"
                title="党建知识库问答"
                sandbox="allow-same-origin allow-scripts allow-forms allow-popups"
              />
            </div>

            {/* 底部提示 */}
            <div className="px-5 py-2 bg-slate-50 border-t border-slate-200">
              <p className="text-[10px] text-gray-400 text-center">
                💡 在上方输入框提问，获取"{query}"的填写规范与要求
              </p>
            </div>
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
}
