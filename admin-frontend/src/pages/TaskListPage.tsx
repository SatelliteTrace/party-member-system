import React, { useState } from "react";
import { Link } from "react-router-dom";
import { FileText, Clock, AlertTriangle, CheckCircle } from "lucide-react";
import { useWorkflowStore } from "../store/useWorkflowStore";
import TaskBadge from "../components/TaskBadge";
import { formatDate, getDeadlineColor } from "../utils/constants";

type TabKey = "pending" | "submitted" | "overdue" | "all";

export default function TaskListPage() {
  const { tasks } = useWorkflowStore();
  const [activeTab, setActiveTab] = useState<TabKey>("pending");

  const tabs: { key: TabKey; label: string; count: number; icon: React.ReactNode }[] = [
    { key: "pending", label: "待提交", count: tasks.filter((t) => t.status === "PENDING").length, icon: <FileText className="w-4 h-4" /> },
    { key: "submitted", label: "待审批", count: tasks.filter((t) => t.status === "SUBMITTED").length, icon: <Clock className="w-4 h-4" /> },
    { key: "overdue", label: "已逾期", count: tasks.filter((t) => t.status === "OVERDUE").length, icon: <AlertTriangle className="w-4 h-4" /> },
    { key: "all", label: "全部", count: tasks.length, icon: <CheckCircle className="w-4 h-4" /> },
  ];

  const filteredTasks = activeTab === "all"
    ? tasks
    : tasks.filter((t) => {
        if (activeTab === "pending") return t.status === "PENDING";
        if (activeTab === "submitted") return t.status === "SUBMITTED";
        if (activeTab === "overdue") return t.status === "OVERDUE";
        return true;
      });

  return (
    <div className="p-6 max-w-6xl mx-auto">
      <h1 className="text-xl font-bold text-gray-800 mb-1">待办任务</h1>
      <p className="text-sm text-gray-500 mb-4">管理所有材料提交、审批和逾期任务</p>

      {/* Tab 切换 */}
      <div className="flex items-center gap-1 bg-white border border-slate-200 rounded-lg p-1 mb-4 w-fit">
        {tabs.map((tab) => (
          <button
            key={tab.key}
            onClick={() => setActiveTab(tab.key)}
            className={`flex items-center gap-2 px-4 py-2 rounded-md text-sm font-medium transition-all ${
              activeTab === tab.key
                ? "bg-[#1564c3] text-white shadow-sm"
                : "text-gray-500 hover:text-gray-700 hover:bg-slate-50"
            }`}
          >
            {tab.icon}
            {tab.label}
            {tab.count > 0 && (
              <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded-full ${
                activeTab === tab.key ? "bg-white/20 text-white" : "bg-red-500 text-white"
              }`}>
                {tab.count}
              </span>
            )}
          </button>
        ))}
      </div>

      {/* 任务列表 */}
      <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
        <table className="w-full">
          <thead>
            <tr className="bg-slate-50 border-b border-slate-200">
              <th className="text-left text-xs font-semibold text-gray-500 px-4 py-3">任务名称</th>
              <th className="text-left text-xs font-semibold text-gray-500 px-4 py-3">发展对象</th>
              <th className="text-left text-xs font-semibold text-gray-500 px-4 py-3">当前节点</th>
              <th className="text-left text-xs font-semibold text-gray-500 px-4 py-3">状态</th>
              <th className="text-left text-xs font-semibold text-gray-500 px-4 py-3">截止日期</th>
              <th className="text-right text-xs font-semibold text-gray-500 px-4 py-3">操作</th>
            </tr>
          </thead>
          <tbody>
            {filteredTasks.length === 0 ? (
              <tr>
                <td colSpan={6} className="text-center py-12 text-gray-400 text-sm">
                  暂无{tabs.find((t) => t.key === activeTab)?.label}任务
                </td>
              </tr>
            ) : (
              filteredTasks.map((task) => (
                <tr
                  key={task.id}
                  className={`border-b border-slate-100 hover:bg-slate-50 transition-colors ${
                    task.is_overdue ? "bg-red-50/30" : ""
                  }`}
                >
                  <td className="px-4 py-3">
                    <p className="text-sm font-medium text-gray-700">{task.task_name}</p>
                    <p className="text-[10px] text-gray-400 mt-0.5">{task.task_type}</p>
                  </td>
                  <td className="px-4 py-3 text-sm text-gray-600">{task.member_name}</td>
                  <td className="px-4 py-3 text-sm text-gray-600">{task.node_name}</td>
                  <td className="px-4 py-3">
                    <TaskBadge status={task.status} />
                  </td>
                  <td className="px-4 py-3">
                    <span className={`text-xs ${getDeadlineColor(task.days_until_deadline || null, task.is_overdue)}`}>
                      {task.deadline ? formatDate(task.deadline) : "—"}
                      {task.is_overdue
                        ? ` (逾期${Math.abs(task.days_until_deadline || 0)}天)`
                        : task.days_until_deadline !== null && task.days_until_deadline !== undefined
                        ? ` (剩${task.days_until_deadline}天)`
                        : ""}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <Link
                      to={`/tasks/${task.id}`}
                      className="text-xs text-[#1564c3] font-medium hover:underline"
                    >
                      查看 →
                    </Link>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
