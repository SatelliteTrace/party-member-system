import React from "react";
import { STATUS_COLORS } from "../utils/constants";
import type { TaskStatus } from "../types";

export default function TaskBadge({ status }: { status: TaskStatus }) {
  const config = STATUS_COLORS[status];
  const Icon = status === "OVERDUE" ? "⚠" : status === "APPROVED" ? "✓" : status === "REJECTED" ? "✗" : null;

  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[10px] font-bold ${config.bg} ${config.text} ${config.border} border ${status === "OVERDUE" ? "overdue-blink" : ""}`}>
      {Icon && <span>{Icon}</span>}
      {config.label}
    </span>
  );
}
