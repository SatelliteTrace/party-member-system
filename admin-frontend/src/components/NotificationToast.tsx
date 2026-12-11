import React from "react";
import { motion, AnimatePresence } from "motion/react";
import { Bell, X, AlertTriangle, CheckCircle, Info, XCircle } from "lucide-react";
import { useWorkflowStore } from "../store/useWorkflowStore";
import { NOTIFICATION_TYPE_CONFIG } from "../utils/constants";

export default function NotificationToast() {
  const { toasts, dismissToast } = useWorkflowStore();

  return (
    <div className="fixed top-4 right-4 z-50 flex flex-col gap-2 max-w-sm">
      <AnimatePresence>
        {toasts.map((toast) => {
          const config = NOTIFICATION_TYPE_CONFIG[toast.type] || NOTIFICATION_TYPE_CONFIG.NODE_ADVANCED;
          const Icon =
            toast.type === "OVERDUE_ALERT" ? AlertTriangle :
            toast.type === "TASK_APPROVED" || toast.type === "NODE_ADVANCED" ? CheckCircle :
            toast.type === "TASK_REJECTED" ? XCircle :
            toast.type === "TASK_SUBMITTED" ? Info :
            Bell;

          return (
            <motion.div
              key={toast.id}
              initial={{ opacity: 0, x: 300, scale: 0.9 }}
              animate={{ opacity: 1, x: 0, scale: 1 }}
              exit={{ opacity: 0, x: 300, scale: 0.9 }}
              transition={{ type: "spring", stiffness: 300, damping: 30 }}
              className={`bg-white rounded-xl shadow-lg border border-slate-200 overflow-hidden min-w-[300px]`}
            >
              {/* 通知卡片 */}
              <div className="flex items-start gap-3 p-3">
                <div className={`w-9 h-9 rounded-lg flex items-center justify-center flex-shrink-0 ${config.bg}`}>
                  <Icon className={`w-5 h-5 ${config.color}`} />
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded ${config.bg} ${config.color}`}>
                      {config.label}
                    </span>
                    <span className="text-[10px] text-gray-400">
                      {new Date(toast.created_at).toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit" })}
                    </span>
                  </div>
                  <p className="text-sm font-semibold text-gray-800 mt-1">{toast.title}</p>
                  <p className="text-xs text-gray-500 mt-0.5 leading-relaxed">{toast.content}</p>
                </div>
                <button
                  onClick={() => dismissToast(toast.id)}
                  className="p-1 text-gray-300 hover:text-gray-500 flex-shrink-0"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              </div>

              {/* 通知来源标识 */}
              <div className="px-3 py-1.5 bg-slate-50 border-t border-slate-100 flex items-center justify-between">
                <span className="text-[9px] text-gray-400">党建问答系统通知</span>
                <span className="text-[9px] text-[#1564c3] font-medium">点击查看详情 →</span>
              </div>
            </motion.div>
          );
        })}
      </AnimatePresence>
    </div>
  );
}
