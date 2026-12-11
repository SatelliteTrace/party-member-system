/**
 * 任务列表 - TaskList
 * 
 * 功能：
 * - 显示我的待办任务
 * - 支持按状态筛选
 * - 链接到任务详情页
 */
import React, { useState, useEffect } from "react";
import { listMyTasks, listPendingApprovals } from "../utils/workflowApi";
import type { TaskItem } from "../types";

interface TaskListProps {
  type?: "my-tasks" | "pending-approval";
  onTaskClick?: (taskId: number) => void;
}

const TaskList: React.FC<TaskListProps> = ({ type = "my-tasks", onTaskClick }) => {
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<"all" | "pending" | "submitted" | "approved" | "rejected" | "overdue">("all");

  // 加载任务数据
  useEffect(() => {
    async function loadTasks() {
      try {
        setLoading(true);
        setError(null);

        let data: TaskItem[];
        if (type === "pending-approval") {
          data = await listPendingApprovals();
        } else {
          data = await listMyTasks();
        }

        setTasks(data);
      } catch (err) {
        console.error("加载任务失败:", err);
        setError(err instanceof Error ? err.message : "加载失败");
      } finally {
        setLoading(false);
      }
    }

    loadTasks();
  }, [type]);

  // 筛选任务
  const filteredTasks = tasks.filter((task) => {
    if (filter === "all") return true;
    if (filter === "pending") return task.status === "PENDING";
    if (filter === "submitted") return task.status === "SUBMITTED";
    if (filter === "approved") return task.status === "APPROVED";
    if (filter === "rejected") return task.status === "REJECTED";
    if (filter === "overdue") return task.is_overdue;
    return true;
  });

  // 获取状态显示文本
  const getStatusText = (status: string) => {
    const statusMap: Record<string, string> = {
      "PENDING": "待处理",
      "SUBMITTED": "已提交",
      "APPROVED": "已通过",
      "REJECTED": "已驳回",
      "OVERDUE": "已逾期",
    };
    return statusMap[status] || status;
  };

  // 获取状态样式
  const getStatusStyle = (status: string) => {
    if (status === "PENDING") return "text-yellow-600 bg-yellow-50";
    if (status === "SUBMITTED") return "text-blue-600 bg-blue-50";
    if (status === "APPROVED") return "text-green-600 bg-green-50";
    if (status === "REJECTED") return "text-red-600 bg-red-50";
    if (status === "OVERDUE") return "text-red-600 bg-red-50";
    return "text-gray-600 bg-gray-50";
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-gray-500">加载中...</div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-lg p-4 m-4">
        <div className="text-red-600">⚠️ {error}</div>
      </div>
    );
  }

  return (
    <div className="p-6 max-w-7xl mx-auto">
      {/* 页面标题 */}
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-gray-900">
          {type === "pending-approval" ? "待审批任务" : "我的任务"}
        </h1>
        <p className="text-gray-600 mt-1">
          {type === "pending-approval" 
            ? "需要您审批的任务列表" 
            : "您的所有待办任务"}
        </p>
      </div>

      {/* 筛选栏 */}
      <div className="mb-6 flex space-x-2">
        <button
          onClick={() => setFilter("all")}
          className={`px-4 py-2 rounded-lg text-sm font-medium ${
            filter === "all"
              ? "bg-blue-600 text-white"
              : "bg-gray-100 text-gray-600 hover:bg-gray-200"
          }`}
        >
          全部
        </button>
        <button
          onClick={() => setFilter("pending")}
          className={`px-4 py-2 rounded-lg text-sm font-medium ${
            filter === "pending"
              ? "bg-blue-600 text-white"
              : "bg-gray-100 text-gray-600 hover:bg-gray-200"
          }`}
        >
          待处理
        </button>
        <button
          onClick={() => setFilter("submitted")}
          className={`px-4 py-2 rounded-lg text-sm font-medium ${
            filter === "submitted"
              ? "bg-blue-600 text-white"
              : "bg-gray-100 text-gray-600 hover:bg-gray-200"
          }`}
        >
          已提交
        </button>
        <button
          onClick={() => setFilter("approved")}
          className={`px-4 py-2 rounded-lg text-sm font-medium ${
            filter === "approved"
              ? "bg-blue-600 text-white"
              : "bg-gray-100 text-gray-600 hover:bg-gray-200"
          }`}
        >
          已通过
        </button>
        <button
          onClick={() => setFilter("overdue")}
          className={`px-4 py-2 rounded-lg text-sm font-medium ${
            filter === "overdue"
              ? "bg-red-600 text-white"
              : "bg-gray-100 text-gray-600 hover:bg-gray-200"
          }`}
        >
          逾期任务
        </button>
      </div>

      {/* 任务列表 */}
      {filteredTasks.length === 0 ? (
        <div className="bg-gray-50 rounded-lg p-8 text-center text-gray-500">
          {filter === "all" ? "暂无任务" : "该筛选条件下暂无任务"}
        </div>
      ) : (
        <div className="bg-white rounded-lg shadow overflow-hidden">
          <table className="min-w-full divide-y divide-gray-200">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  任务名称
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  党员
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  节点
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  类型
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  状态
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  截止日期
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  操作
                </th>
              </tr>
            </thead>
            <tbody className="bg-white divide-y divide-gray-200">
              {filteredTasks.map((task) => (
                <tr
                  key={task.id}
                  className="hover:bg-gray-50 cursor-pointer"
                  onClick={() => onTaskClick && onTaskClick(task.id)}
                >
                  <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-gray-900">
                    {task.task_name}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-600">
                    {task.member_name || "-"}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-600">
                    {task.node_name || "-"}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-600">
                    {task.task_type === "MATERIAL_SUBMIT" ? "材料提交" :
                     task.task_type === "OFFLINE_MEETING" ? "线下会议" :
                     task.task_type === "APPROVAL" ? "审批" : task.task_type}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap">
                    <span className={`px-2 py-1 rounded text-xs font-medium ${getStatusStyle(task.status)}`}>
                      {getStatusText(task.status)}
                    </span>
                    {task.is_overdue && (
                      <span className="ml-2 text-red-600 text-xs">⚠️ 逾期</span>
                    )}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-600">
                    {task.deadline ? (
                      <span className={task.is_overdue ? "text-red-600 font-medium" : ""}>
                        {new Date(task.deadline).toLocaleDateString("zh-CN")}
                        {task.days_until_deadline !== undefined && task.days_until_deadline >= 0 && (
                          <span className="ml-1 text-gray-500 text-xs">
                            (还剩{task.days_until_deadline}天)
                          </span>
                        )}
                      </span>
                    ) : "-"}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm">
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        onTaskClick && onTaskClick(task.id);
                      }}
                      className="text-blue-600 hover:text-blue-800"
                    >
                      查看详情
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* 统计信息 */}
      <div className="mt-4 text-sm text-gray-600">
        共 {filteredTasks.length} 个任务
        {filter !== "all" && (
          <span className="ml-2">
            (已筛选: {filter === "pending" ? "待处理" :
                        filter === "submitted" ? "已提交" :
                        filter === "approved" ? "已通过" :
                        filter === "overdue" ? "逾期任务" : filter})
          </span>
        )}
      </div>
    </div>
  );
};

export default TaskList;
