import React from "react";
import { Link } from "react-router-dom";
import { Bell, CheckCheck } from "lucide-react";
import { useWorkflowStore } from "../store/useWorkflowStore";
import { NOTIFICATION_TYPE_CONFIG, formatDate } from "../utils/constants";

export default function NotificationPage() {
  const { notifications, markNotificationRead, markAllNotificationsRead } = useWorkflowStore();

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  return (
    <div className="p-6 max-w-3xl mx-auto">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h1 className="text-xl font-bold text-gray-800">通知中心</h1>
          <p className="text-sm text-gray-500 mt-0.5">
            共 {notifications.length} 条通知 · {unreadCount} 条未读
          </p>
        </div>
        {unreadCount > 0 && (
          <button
            onClick={markAllNotificationsRead}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs text-[#1564c3] bg-[#1564c3]/5 hover:bg-[#1564c3]/10 rounded-lg transition-colors"
          >
            <CheckCheck className="w-3.5 h-3.5" />
            全部标为已读
          </button>
        )}
      </div>

      <div className="space-y-2">
        {notifications.length === 0 ? (
          <div className="text-center py-12 text-gray-400">
            <Bell className="w-8 h-8 mx-auto mb-2 opacity-30" />
            <p className="text-sm">暂无通知</p>
          </div>
        ) : (
          notifications.map((n) => {
            const config = NOTIFICATION_TYPE_CONFIG[n.type as keyof typeof NOTIFICATION_TYPE_CONFIG] || NOTIFICATION_TYPE_CONFIG.NODE_ADVANCED;
            return (
              <div
                key={n.id}
                className={`bg-white border rounded-lg p-3 flex items-start gap-3 transition-colors ${
                  n.is_read ? "border-slate-200" : "border-[#1564c3]/30 bg-[#1564c3]/3"
                }`}
              >
                <div className={`w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0 ${config.bg}`}>
                  <Bell className={`w-4 h-4 ${config.color}`} />
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded ${config.bg} ${config.color}`}>
                      {config.label}
                    </span>
                    {!n.is_read && <span className="w-2 h-2 rounded-full bg-[#1564c3] animate-pulse" />}
                  </div>
                  <p className="text-sm font-semibold text-gray-800 mt-1">{n.title}</p>
                  <p className="text-xs text-gray-500 mt-0.5">{n.content}</p>
                  <p className="text-[10px] text-gray-400 mt-1">{formatDate(n.created_at)}</p>
                </div>
                {!n.is_read && (
                  <button
                    onClick={() => markNotificationRead(n.id)}
                    className="text-[10px] text-[#1564c3] hover:underline flex-shrink-0"
                  >
                    标为已读
                  </button>
                )}
                {n.related_type === "task" && n.related_id && (
                  <Link
                    to={`/tasks/${n.related_id}`}
                    className="text-[10px] text-[#1564c3] hover:underline flex-shrink-0"
                  >
                    查看 →
                  </Link>
                )}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
