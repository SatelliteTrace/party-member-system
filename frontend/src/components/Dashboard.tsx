/**
 * 工作台首页 - Dashboard
 * 
 * 功能：
 * - 统计卡片（待办任务、待审批、逾期任务、进行中流程）
 * - 流程实例列表（带进度条）
 * - 近期日历视图（简化版）
 */
import React, { useState, useEffect } from "react";
import { getDashboardStats, listWorkflowInstances, listMyTasks } from "../utils/workflowApi";
import type { DashboardStats, WorkflowInstance, TaskItem } from "../types";

const Dashboard: React.FC = () => {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [instances, setInstances] = useState<WorkflowInstance[]>([]);
  const [recentTasks, setRecentTasks] = useState<TaskItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // 加载数据
  useEffect(() => {
    async function loadData() {
      try {
        setLoading(true);
        setError(null);

        // 并行加载数据
        const [statsData, instancesData, tasksData] = await Promise.all([
          getDashboardStats(),
          listWorkflowInstances({ limit: 10 }),
          listMyTasks({ limit: 5 }),
        ]);

        setStats(statsData);
        setInstances(instancesData);
        setRecentTasks(tasksData);
      } catch (err) {
        console.error("加载工作台数据失败:", err);
        setError(err instanceof Error ? err.message : "加载失败");
      } finally {
        setLoading(false);
      }
    }

    loadData();
  }, []);

  // 计算进度条颜色
  const getProgressColor = (percentage: number) => {
    if (percentage < 30) return "bg-red-500";
    if (percentage < 70) return "bg-yellow-500";
    return "bg-green-500";
  };

  // 获取状态显示文本
  const getStatusText = (status: string) => {
    const statusMap: Record<string, string> = {
      "IN_PROGRESS": "进行中",
      "COMPLETED": "已完成",
      "REJECTED": "已驳回",
    };
    return statusMap[status] || status;
  };

  // 获取状态样式
  const getStatusStyle = (status: string) => {
    if (status === "IN_PROGRESS") return "text-blue-600 bg-blue-50";
    if (status === "COMPLETED") return "text-green-600 bg-green-50";
    if (status === "REJECTED") return "text-red-600 bg-red-50";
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
        <h1 className="text-2xl font-bold text-gray-900">工作台</h1>
        <p className="text-gray-600 mt-1">支部工作管理台账系统</p>
      </div>

      {/* 统计卡片 */}
      {stats && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
          {/* 待办任务 */}
          <div className="bg-white rounded-lg shadow p-5 border-l-4 border-blue-500">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm text-gray-600 mb-1">待办任务</p>
                <p className="text-3xl font-bold text-gray-900">{stats.pending_tasks}</p>
              </div>
              <div className="bg-blue-100 p-3 rounded-full">
                <svg className="w-6 h-6 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" />
                </svg>
              </div>
            </div>
            <button
              onClick={() => window.location.href = "/tasks"}
              className="text-blue-600 text-sm mt-3 hover:underline"
            >
              查看详情 →
            </button>
          </div>

          {/* 待审批 */}
          <div className="bg-white rounded-lg shadow p-5 border-l-4 border-yellow-500">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm text-gray-600 mb-1">待审批</p>
                <p className="text-3xl font-bold text-gray-900">{stats.pending_approvals}</p>
              </div>
              <div className="bg-yellow-100 p-3 rounded-full">
                <svg className="w-6 h-6 text-yellow-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
              </div>
            </div>
            <button
              onClick={() => window.location.href = "/approvals"}
              className="text-yellow-600 text-sm mt-3 hover:underline"
            >
              查看详情 →
            </button>
          </div>

          {/* 逾期任务 */}
          <div className="bg-white rounded-lg shadow p-5 border-l-4 border-red-500">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm text-gray-600 mb-1">逾期任务</p>
                <p className="text-3xl font-bold text-red-600">{stats.overdue_tasks}</p>
              </div>
              <div className="bg-red-100 p-3 rounded-full">
                <svg className="w-6 h-6 text-red-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
              </div>
            </div>
            <button
              onClick={() => window.location.href = "/tasks?filter=overdue"}
              className="text-red-600 text-sm mt-3 hover:underline"
            >
              立即处理 →
            </button>
          </div>

          {/* 进行中流程 */}
          <div className="bg-white rounded-lg shadow p-5 border-l-4 border-green-500">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm text-gray-600 mb-1">进行中流程</p>
                <p className="text-3xl font-bold text-gray-900">{stats.active_instances}</p>
              </div>
              <div className="bg-green-100 p-3 rounded-full">
                <svg className="w-6 h-6 text-green-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 10V3L4 14h7v7l9-11h-7z" />
                </svg>
              </div>
            </div>
            <button
              onClick={() => window.location.href = "/workflow"}
              className="text-green-600 text-sm mt-3 hover:underline"
            >
              查看全部 →
            </button>
          </div>
        </div>
      )}

      {/* 我的流程实例 */}
      <div className="mb-8">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-gray-900">📋 我的流程实例</h2>
          <button
            onClick={() => window.location.href = "/workflow"}
            className="text-blue-600 text-sm hover:underline"
          >
            查看全部 →
          </button>
        </div>

        {instances.length === 0 ? (
          <div className="bg-gray-50 rounded-lg p-8 text-center text-gray-500">
            暂无流程实例。点击"新建流程"开始。
          </div>
        ) : (
          <div className="space-y-4">
            {instances.map((instance) => (
              <div
                key={instance.id}
                className="bg-white rounded-lg shadow p-5 hover:shadow-md transition-shadow cursor-pointer"
                onClick={() => window.location.href = `/workflow/${instance.id}`}
              >
                <div className="flex items-center justify-between mb-3">
                  <div>
                    <h3 className="font-medium text-gray-900">
                      {instance.member_name || "未知党员"} - {instance.template_name || "未知流程"}
                    </h3>
                    <p className="text-sm text-gray-600 mt-1">
                      当前节点：{instance.current_node_name || "未知"}
                    </p>
                  </div>
                  <span className={`px-2 py-1 rounded text-xs font-medium ${getStatusStyle(instance.status)}`}>
                    {getStatusText(instance.status)}
                  </span>
                </div>

                {/* 进度条 */}
                <div className="mb-2">
                  <div className="flex items-center justify-between text-sm text-gray-600 mb-1">
                    <span>进度</span>
                    <span>{instance.progress_percentage || 0}%</span>
                  </div>
                  <div className="w-full bg-gray-200 rounded-full h-2.5">
                    <div
                      className={`h-2.5 rounded-full ${getProgressColor(instance.progress_percentage || 0)}`}
                      style={{ width: `${instance.progress_percentage || 0}%` }}
                    ></div>
                  </div>
                </div>

                {/* 待办提示 */}
                {instance.tasks && instance.tasks.length > 0 && (
                  <div className="mt-3 pt-3 border-t border-gray-100">
                    <p className="text-sm text-gray-600">
                      待办：{instance.tasks.filter(t => t.status === "PENDING").length} 个任务
                      {instance.tasks.some(t => t.is_overdue) && (
                        <span className="ml-2 text-red-600 font-medium">⚠️ 有逾期任务</span>
                      )}
                    </p>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* 近期任务 */}
      <div className="mb-8">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-gray-900">⏰ 近期任务</h2>
          <button
            onClick={() => window.location.href = "/tasks"}
            className="text-blue-600 text-sm hover:underline"
          >
            查看全部 →
          </button>
        </div>

        {recentTasks.length === 0 ? (
          <div className="bg-gray-50 rounded-lg p-8 text-center text-gray-500">
            暂无待办任务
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
                    状态
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    截止日期
                  </th>
                </tr>
              </thead>
              <tbody className="bg-white divide-y divide-gray-200">
                {recentTasks.map((task) => (
                  <tr
                    key={task.id}
                    className="hover:bg-gray-50 cursor-pointer"
                    onClick={() => window.location.href = `/tasks/${task.id}`}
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
                    <td className="px-6 py-4 whitespace-nowrap">
                      <span className={`px-2 py-1 rounded text-xs font-medium ${
                        task.status === "PENDING" ? "text-yellow-600 bg-yellow-50" :
                        task.status === "SUBMITTED" ? "text-blue-600 bg-blue-50" :
                        task.status === "APPROVED" ? "text-green-600 bg-green-50" :
                        task.status === "REJECTED" ? "text-red-600 bg-red-50" :
                        "text-gray-600 bg-gray-50"
                      }`}>
                        {task.status === "PENDING" ? "待处理" :
                         task.status === "SUBMITTED" ? "已提交" :
                         task.status === "APPROVED" ? "已通过" :
                         task.status === "REJECTED" ? "已驳回" : task.status}
                      </span>
                      {task.is_overdue && (
                        <span className="ml-2 text-red-600">⚠️ 逾期</span>
                      )}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-600">
                      {task.deadline ? (
                        <span className={task.is_overdue ? "text-red-600 font-medium" : ""}>
                          {new Date(task.deadline).toLocaleDateString("zh-CN")}
                          {task.days_until_deadline !== undefined && task.days_until_deadline >= 0 && (
                            <span className="ml-1 text-gray-500">
                              (还剩{task.days_until_deadline}天)
                            </span>
                          )}
                        </span>
                      ) : "-"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};

export default Dashboard;
