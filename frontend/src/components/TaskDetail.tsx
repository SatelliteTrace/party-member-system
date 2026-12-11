/**
 * 任务详情 - TaskDetail
 * 
 * 功能：
 * - 显示任务详细信息
 * - 提交材料（PENDING状态）
 * - 审批通过/驳回（SUBMITTED状态）
 * - 查看任务历史
 *
 * 注意：本组件不依赖 react-router-dom，通过 props 接收 taskId 和 onBack 回调。
 */
import React, { useState, useEffect } from "react";
import { getTask, submitTask, approveTask, rejectTask, getTaskHistory } from "../utils/workflowApi";
import type { TaskItem } from "../types";

interface TaskDetailProps {
  /** 任务 ID */
  taskId: number;
  /** 返回上一页的回调 */
  onBack: () => void;
}

const TaskDetail: React.FC<TaskDetailProps> = ({ taskId, onBack }) => {
  const [task, setTask] = useState<TaskItem | null>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionLoading, setActionLoading] = useState(false);
  
  // 提交材料的表单
  const [comment, setComment] = useState("");
  const [showSubmitForm, setShowSubmitForm] = useState(false);
  
  // 审批表单
  const [approveComment, setApproveComment] = useState("");
  const [showApproveForm, setShowApproveForm] = useState(false);
  const [rejectReason, setRejectReason] = useState("");
  const [showRejectForm, setShowRejectForm] = useState(false);

  // 加载任务详情
  useEffect(() => {
    async function loadTask() {
      try {
        setLoading(true);
        setError(null);

        const [taskData, historyData] = await Promise.all([
          getTask(taskId),
          getTaskHistory(taskId),
        ]);

        setTask(taskData);
        setHistory(historyData.history || []);
      } catch (err) {
        console.error("加载任务详情失败:", err);
        setError(err instanceof Error ? err.message : "加载失败");
      } finally {
        setLoading(false);
      }
    }

    loadTask();
  }, [taskId]);

  // 提交任务
  const handleSubmit = async () => {
    if (!task) return;

    try {
      setActionLoading(true);
      const updatedTask = await submitTask(task.id, {
        comment: comment || undefined,
      });

      setTask(updatedTask);
      setShowSubmitForm(false);
      setComment("");
      alert("任务提交成功！");
    } catch (err) {
      console.error("提交任务失败:", err);
      alert(err instanceof Error ? err.message : "提交失败");
    } finally {
      setActionLoading(false);
    }
  };

  // 审批通过
  const handleApprove = async () => {
    if (!task) return;

    try {
      setActionLoading(true);
      const updatedTask = await approveTask(task.id, {
        comment: approveComment || undefined,
      });

      setTask(updatedTask);
      setShowApproveForm(false);
      setApproveComment("");
      
      // 重新加载历史
      const historyData = await getTaskHistory(task.id);
      setHistory(historyData.history || []);
      
      alert("审批通过！");
    } catch (err) {
      console.error("审批通过失败:", err);
      alert(err instanceof Error ? err.message : "审批失败");
    } finally {
      setActionLoading(false);
    }
  };

  // 审批驳回
  const handleReject = async () => {
    if (!task || !rejectReason.trim()) {
      alert("请输入驳回理由");
      return;
    }

    try {
      setActionLoading(true);
      const updatedTask = await rejectTask(task.id, {
        reason: rejectReason,
      });

      setTask(updatedTask);
      setShowRejectForm(false);
      setRejectReason("");
      
      // 重新加载历史
      const historyData = await getTaskHistory(task.id);
      setHistory(historyData.history || []);
      
      alert("任务已驳回！");
    } catch (err) {
      console.error("审批驳回失败:", err);
      alert(err instanceof Error ? err.message : "驳回失败");
    } finally {
      setActionLoading(false);
    }
  };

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

  if (error || !task) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-lg p-4 m-4">
        <div className="text-red-600">⚠️ {error || "任务不存在"}</div>
        <button
          onClick={onBack}
          className="mt-2 text-blue-600 hover:underline"
        >
          返回
        </button>
      </div>
    );
  }

  return (
    <div className="p-6 max-w-4xl mx-auto">
      {/* 页面标题 */}
      <div className="mb-6">
        <button
          onClick={onBack}
          className="text-blue-600 text-sm hover:underline mb-2"
        >
          ← 返回任务列表
        </button>
        <h1 className="text-2xl font-bold text-gray-900">任务详情</h1>
      </div>

      {/* 任务信息卡片 */}
      <div className="bg-white rounded-lg shadow p-6 mb-6">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-xl font-semibold text-gray-900">{task.task_name}</h2>
          <span className={`px-3 py-1 rounded-full text-sm font-medium ${getStatusStyle(task.status)}`}>
            {getStatusText(task.status)}
          </span>
        </div>

        <div className="grid grid-cols-2 gap-4 mb-6">
          <div>
            <p className="text-sm text-gray-600">党员</p>
            <p className="font-medium text-gray-900">{task.member_name || "-"}</p>
          </div>
          <div>
            <p className="text-sm text-gray-600">节点</p>
            <p className="font-medium text-gray-900">{task.node_name || "-"}</p>
          </div>
          <div>
            <p className="text-sm text-gray-600">任务类型</p>
            <p className="font-medium text-gray-900">
              {task.task_type === "MATERIAL_SUBMIT" ? "材料提交" :
               task.task_type === "OFFICE_MEETING" ? "线下会议" :
               task.task_type === "APPROVAL" ? "审批" : task.task_type}
            </p>
          </div>
          <div>
            <p className="text-sm text-gray-600">截止日期</p>
            <p className={`font-medium ${task.is_overdue ? "text-red-600" : "text-gray-900"}`}>
              {task.deadline ? (
                <>
                  {new Date(task.deadline).toLocaleDateString("zh-CN")}
                  {task.is_overdue && <span className="ml-2 text-red-600">⚠️ 已逾期</span>}
                  {task.days_until_deadline !== undefined && task.days_until_deadline >= 0 && (
                    <span className="ml-2 text-gray-500 text-sm">
                      (还剩{task.days_until_deadline}天)
                    </span>
                  )}
                </>
              ) : "-"}
            </p>
          </div>
        </div>

        {/* 操作按钮 */}
        <div className="flex space-x-3">
          {/* 待处理状态：显示提交按钮 */}
          {task.status === "PENDING" && (
            <button
              onClick={() => setShowSubmitForm(true)}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700"
            >
              提交材料
            </button>
          )}

          {/* 已提交状态：显示审批按钮（审批人可见） */}
          {task.status === "SUBMITTED" && (
            <>
              <button
                onClick={() => setShowApproveForm(true)}
                className="px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700"
              >
                审批通过
              </button>
              <button
                onClick={() => setShowRejectForm(true)}
                className="px-4 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700"
              >
                审批驳回
              </button>
            </>
          )}

          {/* 已驳回状态：显示重新提交按钮 */}
          {task.status === "REJECTED" && (
            <button
              onClick={() => setShowSubmitForm(true)}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700"
            >
              重新提交
            </button>
          )}
        </div>
      </div>

      {/* 提交表单弹窗 */}
      {showSubmitForm && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg p-6 max-w-md w-full">
            <h3 className="text-lg font-semibold mb-4">提交任务</h3>
            <div className="mb-4">
              <label className="block text-sm font-medium text-gray-700 mb-2">
                备注（可选）
              </label>
              <textarea
                value={comment}
                onChange={(e) => setComment(e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                rows={3}
                placeholder="输入备注信息..."
              />
            </div>
            <div className="flex justify-end space-x-3">
              <button
                onClick={() => {
                  setShowSubmitForm(false);
                  setComment("");
                }}
                className="px-4 py-2 border border-gray-300 rounded-lg hover:bg-gray-50"
              >
                取消
              </button>
              <button
                onClick={handleSubmit}
                disabled={actionLoading}
                className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50"
              >
                {actionLoading ? "提交中..." : "确认提交"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* 审批通过表单弹窗 */}
      {showApproveForm && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg p-6 max-w-md w-full">
            <h3 className="text-lg font-semibold mb-4">审批通过</h3>
            <div className="mb-4">
              <label className="block text-sm font-medium text-gray-700 mb-2">
                审批意见（可选）
              </label>
              <textarea
                value={approveComment}
                onChange={(e) => setApproveComment(e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                rows={3}
                placeholder="输入审批意见..."
              />
            </div>
            <div className="flex justify-end space-x-3">
              <button
                onClick={() => {
                  setShowApproveForm(false);
                  setApproveComment("");
                }}
                className="px-4 py-2 border border-gray-300 rounded-lg hover:bg-gray-50"
              >
                取消
              </button>
              <button
                onClick={handleApprove}
                disabled={actionLoading}
                className="px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 disabled:opacity-50"
              >
                {actionLoading ? "审批中..." : "确认通过"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* 审批驳回表单弹窗 */}
      {showRejectForm && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg p-6 max-w-md w-full">
            <h3 className="text-lg font-semibold mb-4">审批驳回</h3>
            <div className="mb-4">
              <label className="block text-sm font-medium text-gray-700 mb-2">
                驳回理由 <span className="text-red-500">*</span>
              </label>
              <textarea
                value={rejectReason}
                onChange={(e) => setRejectReason(e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                rows={3}
                placeholder="请输入驳回理由..."
              />
            </div>
            <div className="flex justify-end space-x-3">
              <button
                onClick={() => {
                  setShowRejectForm(false);
                  setRejectReason("");
                }}
                className="px-4 py-2 border border-gray-300 rounded-lg hover:bg-gray-50"
              >
                取消
              </button>
              <button
                onClick={handleReject}
                disabled={actionLoading || !rejectReason.trim()}
                className="px-4 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700 disabled:opacity-50"
              >
                {actionLoading ? "驳回中..." : "确认驳回"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* 任务历史 */}
      {history.length > 0 && (
        <div className="bg-white rounded-lg shadow p-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">📝 任务历史</h3>
          <div className="space-y-3">
            {history.map((record, index) => (
              <div key={index} className="flex items-start space-x-3 pb-3 border-b border-gray-100 last:border-0">
                <div className={`mt-1 w-2 h-2 rounded-full ${
                  record.action === "APPROVE" ? "bg-green-500" : "bg-red-500"
                }`} />
                <div className="flex-1">
                  <p className="text-sm font-medium text-gray-900">
                    {record.action === "APPROVE" ? "✅ 审批通过" : "❌ 审批驳回"}
                  </p>
                  <p className="text-sm text-gray-600">{record.comment}</p>
                  <p className="text-xs text-gray-500 mt-1">
                    {record.approver_name} · {new Date(record.created_at).toLocaleString("zh-CN")}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

export default TaskDetail;
