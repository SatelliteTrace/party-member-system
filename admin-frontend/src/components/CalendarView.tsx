import React, { useState } from "react";
import { ChevronLeft, ChevronRight, Calendar as CalIcon } from "lucide-react";
import type { TaskItem } from "../types";

interface CalendarViewProps {
  tasks: TaskItem[];
  onTaskClick?: (task: TaskItem) => void;
}

export default function CalendarView({ tasks, onTaskClick }: CalendarViewProps) {
  const [currentDate, setCurrentDate] = useState(new Date());

  const year = currentDate.getFullYear();
  const month = currentDate.getMonth();
  const today = new Date();

  // 当月天数
  const daysInMonth = new Date(year, month + 1, 0).getDate();
  // 当月第一天星期几（0=周日）
  const firstDayOfWeek = new Date(year, month, 1).getDay();

  const weekDays = ["日", "一", "二", "三", "四", "五", "六"];
  const monthNames = ["1月", "2月", "3月", "4月", "5月", "6月", "7月", "8月", "9月", "10月", "11月", "12月"];

  // 按日期分组任务
  const tasksByDate: Record<string, TaskItem[]> = {};
  tasks.forEach((t) => {
    if (t.deadline) {
      const d = new Date(t.deadline);
      if (d.getFullYear() === year && d.getMonth() === month) {
        const key = d.getDate();
        if (!tasksByDate[key]) tasksByDate[key] = [];
        tasksByDate[key].push(t);
      }
    }
  });

  const prevMonth = () => setCurrentDate(new Date(year, month - 1, 1));
  const nextMonth = () => setCurrentDate(new Date(year, month + 1, 1));

  // 生成日历格子
  const cells: (number | null)[] = [];
  for (let i = 0; i < firstDayOfWeek; i++) cells.push(null);
  for (let d = 1; d <= daysInMonth; d++) cells.push(d);

  return (
    <div className="bg-white border border-slate-200 rounded-xl p-4">
      {/* 头部 */}
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <CalIcon className="w-4 h-4 text-[#1564c3]" />
          <span className="text-sm font-semibold text-gray-700">
            {year}年 {monthNames[month]}
          </span>
        </div>
        <div className="flex items-center gap-1">
          <button onClick={prevMonth} className="p-1 rounded hover:bg-slate-100 text-gray-400">
            <ChevronLeft className="w-4 h-4" />
          </button>
          <button onClick={nextMonth} className="p-1 rounded hover:bg-slate-100 text-gray-400">
            <ChevronRight className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* 星期表头 */}
      <div className="grid grid-cols-7 gap-1 mb-1">
        {weekDays.map((d) => (
          <div key={d} className="text-center text-[10px] font-bold text-gray-400 py-1">
            {d}
          </div>
        ))}
      </div>

      {/* 日期格子 */}
      <div className="grid grid-cols-7 gap-1">
        {cells.map((day, idx) => {
          if (day === null) return <div key={idx} className="aspect-square" />;

          const isToday = day === today.getDate() && month === today.getMonth() && year === today.getFullYear();
          const dayTasks = tasksByDate[day] || [];
          const hasOverdue = dayTasks.some((t) => t.is_overdue);
          const hasPending = dayTasks.some((t) => t.status === "PENDING");

          return (
            <div
              key={idx}
              className={`aspect-square border rounded-lg p-1 flex flex-col items-center justify-start text-xs relative ${
                isToday
                  ? "border-[#1564c3] bg-[#1564c3]/5"
                  : "border-slate-100 hover:border-slate-200"
              }`}
            >
              <span className={`font-medium ${isToday ? "text-[#1564c3]" : "text-gray-600"}`}>
                {day}
              </span>

              {/* 任务标记点 */}
              {dayTasks.length > 0 && (
                <div className="flex gap-0.5 mt-0.5">
                  {dayTasks.slice(0, 3).map((t, i) => (
                    <button
                      key={i}
                      onClick={() => onTaskClick?.(t)}
                      className={`w-1.5 h-1.5 rounded-full ${
                        t.is_overdue ? "bg-red-500" : t.status === "SUBMITTED" ? "bg-blue-500" : "bg-amber-500"
                      } hover:scale-150 transition-transform`}
                      title={t.task_name}
                    />
                  ))}
                  {dayTasks.length > 3 && (
                    <span className="text-[8px] text-gray-400">+{dayTasks.length - 3}</span>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* 图例 */}
      <div className="flex items-center gap-3 mt-3 pt-3 border-t border-slate-100">
        <span className="flex items-center gap-1 text-[10px] text-gray-400">
          <span className="w-1.5 h-1.5 rounded-full bg-amber-500" /> 待提交
        </span>
        <span className="flex items-center gap-1 text-[10px] text-gray-400">
          <span className="w-1.5 h-1.5 rounded-full bg-blue-500" /> 待审批
        </span>
        <span className="flex items-center gap-1 text-[10px] text-gray-400">
          <span className="w-1.5 h-1.5 rounded-full bg-red-500" /> 逾期
        </span>
      </div>
    </div>
  );
}
