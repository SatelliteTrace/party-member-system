// ==================== 状态常量与工具函数 ====================

import type { TaskStatus } from "../types";

// 状态颜色映射
export const STATUS_COLORS: Record<TaskStatus, {
  bg: string;
  text: string;
  border: string;
  label: string;
  dot: string;
}> = {
  PENDING: {
    bg: "bg-amber-50",
    text: "text-amber-700",
    border: "border-amber-200",
    label: "待提交",
    dot: "bg-amber-500",
  },
  SUBMITTED: {
    bg: "bg-blue-50",
    text: "text-blue-700",
    border: "border-blue-200",
    label: "待审批",
    dot: "bg-blue-500",
  },
  APPROVED: {
    bg: "bg-green-50",
    text: "text-green-700",
    border: "border-green-200",
    label: "已通过",
    dot: "bg-green-500",
  },
  REJECTED: {
    bg: "bg-red-50",
    text: "text-red-700",
    border: "border-red-200",
    label: "已驳回",
    dot: "bg-red-500",
  },
  OVERDUE: {
    bg: "bg-red-50",
    text: "text-red-700",
    border: "border-red-300",
    label: "已逾期",
    dot: "bg-red-600",
  },
};

// 通知类型映射
export const NOTIFICATION_TYPE_CONFIG = {
  DEADLINE_WARNING: { label: "截止提醒", color: "text-amber-600", bg: "bg-amber-50" },
  NODE_ADVANCED: { label: "流程推进", color: "text-blue-600", bg: "bg-blue-50" },
  TASK_APPROVED: { label: "审批通过", color: "text-green-600", bg: "bg-green-50" },
  TASK_REJECTED: { label: "审批驳回", color: "text-red-600", bg: "bg-red-50" },
  OVERDUE_ALERT: { label: "逾期警报", color: "text-red-600", bg: "bg-red-50" },
  TASK_SUBMITTED: { label: "材料提交", color: "text-blue-600", bg: "bg-blue-50" },
};


// 日期格式化
export function formatDate(dateStr?: string): string {
  if (!dateStr) return "—";
  const d = new Date(dateStr);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

// 计算剩余天数
export function daysUntilDeadline(deadline?: string): number | null {
  if (!deadline) return null;
  const target = new Date(deadline);
  const now = new Date();
  return Math.ceil((target.getTime() - now.getTime()) / (1000 * 60 * 60 * 24));
}

// 截止日期预警颜色
export function getDeadlineColor(days: number | null, isOverdue: boolean): string {
  if (isOverdue) return "text-red-600 font-bold";
  if (days === null) return "text-gray-400";
  if (days < 0) return "text-red-600 font-bold";
  if (days <= 3) return "text-orange-600 font-semibold";
  if (days <= 7) return "text-amber-600";
  return "text-gray-500";
}
