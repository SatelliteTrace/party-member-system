/**
 * 流程看板 - WorkflowBoard
 * 
 * 功能：
 * - 可视化显示所有流程实例
 * - 按状态分组（进行中、已完成、已驳回）
 * - 点击查看流程详情
 */
import React, { useState, useEffect } from "react";
import { listWorkflowInstances } from "../utils/workflowApi";
import type { WorkflowInstance } from "../types";

interface WorkflowBoardProps {
  onInstanceClick?: (instanceId: number) => void;
}

const WorkflowBoard: React.FC<WorkflowBoardProps> = ({ onInstanceClick }) => {
  const [instances, setInstances] = useState<WorkflowInstance[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<"all" | "IN_PROGRESS" | "COMPLETED" | "REJECTED">("all");

  // 加载流程实例
  useEffect(() => {
    async function loadInstances() {
      try {
        setLoading(true);
        setError(null);

        const data = await listWorkflowInstances();
        setInstances(data);
      } catch (err) {
        console.error("加载流程实例失败:", err);
        setError(err instanceof Error ? err.message : "加载失败");
      } finally {
        setLoading(false);
      }
    }

    loadInstances();
  }, []);

  // 筛选流程实例
  const filteredInstances = instances.filter((instance) => {
    if (filter === "all") return true;
    return instance.status === filter;
  });

  // 按状态分组
  const groupedInstances = {
    "IN_PROGRESS": filteredInstances.filter((i) => i.status === "IN_PROGRESS"),
    "COMPLETED": filteredInstances.filter((i) => i.status === "COMPLETED"),
    "REJECTED": filteredInstances.filter((i) => i.status === "REJECTED"),
  };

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
        <h1 className="text-2xl font-bold text-gray-900">流程看板</h1>
        <p className="text-gray-600 mt-1">可视化查看所有工作流程实例</p>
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
          onClick={() => setFilter("IN_PROGRESS")}
          className={`px-4 py-2 rounded-lg text-sm font-medium ${
            filter === "IN_PROGRESS"
              ? "bg-blue-600 text-white"
              : "bg-gray-100 text-gray-600 hover:bg-gray-200"
          }`}
        >
          进行中
        </button>
        <button
          onClick={() => setFilter("COMPLETED")}
          className={`px-4 py-2 rounded-lg text-sm font-medium ${
            filter === "COMPLETED"
              ? "bg-blue-600 text-white"
              : "bg-gray-100 text-gray-600 hover:bg-gray-200"
          }`}
        >
          已完成
        </button>
        <button
          onClick={() => setFilter("REJECTED")}
          className={`px-4 py-2 rounded-lg text-sm font-medium ${
            filter === "REJECTED"
              ? "bg-blue-600 text-white"
              : "bg-gray-100 text-gray-600 hover:bg-gray-200"
          }`}
        >
          已驳回
        </button>
      </div>

      {/* 看板视图 */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* 进行中列 */}
        {filter === "all" || filter === "IN_PROGRESS" ? (
          <div>
            <div className="bg-blue-50 rounded-lg p-3 mb-4">
              <h3 className="font-semibold text-blue-900">
                进行中 ({groupedInstances["IN_PROGRESS"].length})
              </h3>
            </div>
            <div className="space-y-3">
              {groupedInstances["IN_PROGRESS"].map((instance) => (
                <div
                  key={instance.id}
                  className="bg-white rounded-lg shadow p-4 hover:shadow-md transition-shadow cursor-pointer border-l-4 border-blue-500"
                  onClick={() => onInstanceClick && onInstanceClick(instance.id)}
                >
                  <h4 className="font-medium text-gray-900 mb-2">
                    {instance.member_name || "未知党员"}
                  </h4>
                  <p className="text-sm text-gray-600 mb-3">
                    {instance.template_name || "未知流程"}
                  </p>
                  
                  {/* 当前节点 */}
                  <div className="mb-3">
                    <p className="text-xs text-gray-500 mb-1">当前节点</p>
                    <p className="text-sm font-medium text-blue-600">
                      {instance.current_node_name || "未知"}
                    </p>
                  </div>

                  {/* 进度条 */}
                  <div className="mb-2">
                    <div className="flex items-center justify-between text-xs text-gray-600 mb-1">
                      <span>进度</span>
                      <span>{instance.progress_percentage || 0}%</span>
                    </div>
                    <div className="w-full bg-gray-200 rounded-full h-2">
                      <div
                        className={`h-2 rounded-full ${getProgressColor(instance.progress_percentage || 0)}`}
                        style={{ width: `${instance.progress_percentage || 0}%` }}
                      ></div>
                    </div>
                  </div>

                  {/* 状态标签 */}
                  <span className={`inline-block px-2 py-1 rounded text-xs font-medium ${getStatusStyle(instance.status)}`}>
                    {getStatusText(instance.status)}
                  </span>
                </div>
              ))}
            </div>
          </div>
        ) : null}

        {/* 已完成列 */}
        {filter === "all" || filter === "COMPLETED" ? (
          <div>
            <div className="bg-green-50 rounded-lg p-3 mb-4">
              <h3 className="font-semibold text-green-900">
                已完成 ({groupedInstances["COMPLETED"].length})
              </h3>
            </div>
            <div className="space-y-3">
              {groupedInstances["COMPLETED"].map((instance) => (
                <div
                  key={instance.id}
                  className="bg-white rounded-lg shadow p-4 hover:shadow-md transition-shadow cursor-pointer border-l-4 border-green-500"
                  onClick={() => onInstanceClick && onInstanceClick(instance.id)}
                >
                  <h4 className="font-medium text-gray-900 mb-2">
                    {instance.member_name || "未知党员"}
                  </h4>
                  <p className="text-sm text-gray-600 mb-3">
                    {instance.template_name || "未知流程"}
                  </p>
                  
                  {/* 完成时间 */}
                  <div className="mb-3">
                    <p className="text-xs text-gray-500 mb-1">完成时间</p>
                    <p className="text-sm text-gray-600">
                      {instance.completed_at
                        ? new Date(instance.completed_at).toLocaleDateString("zh-CN")
                        : "-"}
                    </p>
                  </div>

                  {/* 进度条（100%） */}
                  <div className="mb-2">
                    <div className="flex items-center justify-between text-xs text-gray-600 mb-1">
                      <span>进度</span>
                      <span>100%</span>
                    </div>
                    <div className="w-full bg-gray-200 rounded-full h-2">
                      <div
                        className="h-2 rounded-full bg-green-500"
                        style={{ width: "100%" }}
                      ></div>
                    </div>
                  </div>

                  {/* 状态标签 */}
                  <span className={`inline-block px-2 py-1 rounded text-xs font-medium ${getStatusStyle(instance.status)}`}>
                    {getStatusText(instance.status)}
                  </span>
                </div>
              ))}
            </div>
          </div>
        ) : null}

        {/* 已驳回列 */}
        {filter === "all" || filter === "REJECTED" ? (
          <div>
            <div className="bg-red-50 rounded-lg p-3 mb-4">
              <h3 className="font-semibold text-red-900">
                已驳回 ({groupedInstances["REJECTED"].length})
              </h3>
            </div>
            <div className="space-y-3">
              {groupedInstances["REJECTED"].map((instance) => (
                <div
                  key={instance.id}
                  className="bg-white rounded-lg shadow p-4 hover:shadow-md transition-shadow cursor-pointer border-l-4 border-red-500"
                  onClick={() => onInstanceClick && onInstanceClick(instance.id)}
                >
                  <h4 className="font-medium text-gray-900 mb-2">
                    {instance.member_name || "未知党员"}
                  </h4>
                  <p className="text-sm text-gray-600 mb-3">
                    {instance.template_name || "未知流程"}
                  </p>
                  
                  {/* 当前节点 */}
                  <div className="mb-3">
                    <p className="text-xs text-gray-500 mb-1">当前节点</p>
                    <p className="text-sm font-medium text-red-600">
                      {instance.current_node_name || "未知"}
                    </p>
                  </div>

                  {/* 进度条 */}
                  <div className="mb-2">
                    <div className="flex items-center justify-between text-xs text-gray-600 mb-1">
                      <span>进度</span>
                      <span>{instance.progress_percentage || 0}%</span>
                    </div>
                    <div className="w-full bg-gray-200 rounded-full h-2">
                      <div
                        className={`h-2 rounded-full ${getProgressColor(instance.progress_percentage || 0)}`}
                        style={{ width: `${instance.progress_percentage || 0}%` }}
                      ></div>
                    </div>
                  </div>

                  {/* 状态标签 */}
                  <span className={`inline-block px-2 py-1 rounded text-xs font-medium ${getStatusStyle(instance.status)}`}>
                    {getStatusText(instance.status)}
                  </span>
                </div>
              ))}
            </div>
          </div>
        ) : null}
      </div>

      {/* 空状态 */}
      {filteredInstances.length === 0 && (
        <div className="bg-gray-50 rounded-lg p-8 text-center text-gray-500 mt-8">
          暂无流程实例。点击"新建流程"开始。
        </div>
      )}
    </div>
  );
};

export default WorkflowBoard;
