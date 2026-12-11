import React, { useState } from "react";
import { useParams, useNavigate, Link } from "react-router-dom";
import {
  ArrowLeft, Upload, Check, X, FileText, User, Calendar,
  AlertTriangle, MessageSquare, HelpCircle
} from "lucide-react";
import { useWorkflowStore } from "../store/useWorkflowStore";
import TaskBadge from "../components/TaskBadge";
import StepProgress from "../components/StepProgress";
import KnowledgeDrawer from "../components/KnowledgeDrawer";
import { formatDate, getDeadlineColor, STATUS_COLORS } from "../utils/constants";

export default function TaskDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { tasks, instances, nodes, members, submitTask, approveTask, rejectTask } = useWorkflowStore();
  const [showRejectInput, setShowRejectInput] = useState(false);
  const [rejectReason, setRejectReason] = useState("");
  const [showKnowledge, setShowKnowledge] = useState(false);

  const taskId = parseInt(id || "0");
  const task = tasks.find((t) => t.id === taskId);

  if (!task) {
    return (
      <div className="p-6 text-center">
        <p className="text-gray-400">任务不存在</p>
        <Link to="/tasks" className="text-[#1564c3] text-sm mt-2 inline-block">返回列表</Link>
      </div>
    );
  }

  const instance = instances.find((i) => i.id === task.instance_id);
  const member = members.find((m) => m.id === instance?.member_id);
  const currentNode = nodes.find((n) => n.id === task.node_id);
  const templateNodes = nodes.filter((n) => n.template_id === instance?.template_id);
  const sameNodeTasks = tasks.filter((t) => t.instance_id === task.instance_id && t.node_id === task.node_id);

  const handleSubmit = async () => {
    await submitTask(taskId);
    navigate("/tasks");
  };

  const handleApprove = async () => {
    await approveTask(taskId);
    navigate("/tasks");
  };

  const handleReject = async () => {
    if (!rejectReason.trim()) {
      alert("请填写驳回理由");
      return;
    }
    await rejectTask(taskId, rejectReason);
    setShowRejectInput(false);
    setRejectReason("");
    navigate("/tasks");
  };

  return (
    <div className="p-6 max-w-4xl mx-auto space-y-4">
      {/* 返回 */}
      <button
        onClick={() => navigate("/tasks")}
        className="flex items-center gap-1.5 text-sm text-gray-500 hover:text-[#1564c3] transition-colors"
      >
        <ArrowLeft className="w-4 h-4" />
        返回任务列表
      </button>

      {/* 任务标题卡片 */}
      <div className={`bg-white border-2 ${task.is_overdue ? "border-red-200" : "border-slate-200"} rounded-xl p-5`}>
        <div className="flex items-start justify-between mb-3">
          <div className="flex items-center gap-3">
            <div className={`w-11 h-11 rounded-xl flex items-center justify-center ${
              task.is_overdue ? "bg-red-100" : "bg-[#1564c3]/10"
            }`}>
              {task.is_overdue ? (
                <AlertTriangle className="w-5 h-5 text-red-500" />
              ) : (
                <FileText className="w-5 h-5 text-[#1564c3]" />
              )}
            </div>
            <div>
              <h1 className="text-lg font-bold text-gray-800">{task.task_name}</h1>
              <p className="text-xs text-gray-400 mt-0.5">
                任务 #{task.id} · {task.task_type}
              </p>
            </div>
          </div>
          <TaskBadge status={task.status} />
        </div>

        {/* 关键信息 */}
        <div className="grid grid-cols-3 gap-3 mt-4">
          <div className="bg-slate-50 rounded-lg p-3">
            <p className="text-[10px] text-gray-400 flex items-center gap-1 mb-1">
              <User className="w-3 h-3" /> 发展对象
            </p>
            <p className="text-sm font-medium text-gray-700">{task.member_name}</p>
            <p className="text-[10px] text-gray-400">{member?.department}</p>
          </div>
          <div className="bg-slate-50 rounded-lg p-3">
            <p className="text-[10px] text-gray-400 flex items-center gap-1 mb-1">
              <Calendar className="w-3 h-3" /> 截止日期
            </p>
            <p className={`text-sm font-medium ${getDeadlineColor(task.days_until_deadline || null, task.is_overdue)}`}>
              {task.deadline ? formatDate(task.deadline) : "未设置"}
            </p>
            <p className="text-[10px] text-gray-400">
              {task.is_overdue
                ? `已逾期 ${Math.abs(task.days_until_deadline || 0)} 天`
                : task.days_until_deadline !== null && task.days_until_deadline !== undefined
                ? `剩余 ${task.days_until_deadline} 天`
                : ""}
            </p>
          </div>
          <div className="bg-slate-50 rounded-lg p-3">
            <p className="text-[10px] text-gray-400 mb-1">当前节点</p>
            <p className="text-sm font-medium text-gray-700">{task.node_name}</p>
            <Link to={`/workflow/${task.instance_id}`} className="text-[10px] text-[#1564c3] hover:underline">
              查看完整流程 →
            </Link>
          </div>
        </div>
      </div>

      {/* 流程进度条 */}
      {instance && currentNode && (
        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-semibold text-gray-700">发展党员进度</h3>
            <button
              onClick={() => setShowKnowledge(true)}
              className="flex items-center gap-1 text-xs text-[#1564c3] hover:underline"
            >
              <HelpCircle className="w-3.5 h-3.5" />
              填写规范？
            </button>
          </div>
          <div className="py-3">
            <StepProgress
              nodes={templateNodes}
              currentOrder={currentNode.node_order}
              overdueNodeIds={sameNodeTasks.filter((t) => t.is_overdue).map((t) => t.node_id)}
            />
          </div>

          {/* 同节点其他任务 */}
          <div className="mt-4 pt-4 border-t border-slate-100">
            <p className="text-xs font-semibold text-gray-500 mb-2">本节点全部任务：</p>
            <div className="space-y-1.5">
              {sameNodeTasks.map((t) => (
                <Link
                  key={t.id}
                  to={`/tasks/${t.id}`}
                  className={`flex items-center gap-3 p-2 rounded-lg transition-colors ${
                    t.id === taskId ? "bg-[#1564c3]/5 border border-[#1564c3]/20" : "hover:bg-slate-50"
                  }`}
                >
                  <TaskBadge status={t.status} />
                  <span className="text-sm text-gray-700 flex-1 truncate">{t.task_name}</span>
                  {t.id === taskId && <span className="text-[10px] text-[#1564c3] font-bold">当前</span>}
                </Link>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* 操作区 */}
      <div className="bg-white border border-slate-200 rounded-xl p-5">
        <h3 className="text-sm font-semibold text-gray-700 mb-3">操作</h3>

        {/* 待提交 → 显示提交按钮 */}
        {task.status === "PENDING" && (
          <div className="space-y-3">
            <div className="flex items-center gap-3 p-3 bg-amber-50 border border-amber-200 rounded-lg">
              <Upload className="w-5 h-5 text-amber-500" />
              <div className="flex-1">
                <p className="text-sm font-medium text-amber-700">需要提交材料</p>
                <p className="text-xs text-amber-600 mt-0.5">操作将直接更新实际应用数据库</p>
              </div>
            </div>
            <button
              onClick={handleSubmit}
              className="w-full py-3 bg-[#1564c3] text-white rounded-lg font-medium text-sm hover:bg-[#0d4a9e] transition-colors flex items-center justify-center gap-2"
            >
              <Upload className="w-4 h-4" />
              提交材料
            </button>
          </div>
        )}

        {/* 待审批 → 显示审批按钮 */}
        {task.status === "SUBMITTED" && (
          <div className="space-y-3">
            <div className="flex items-center gap-3 p-3 bg-blue-50 border border-blue-200 rounded-lg">
              <MessageSquare className="w-5 h-5 text-blue-500" />
              <div className="flex-1">
                <p className="text-sm font-medium text-blue-700">材料已提交，等待审批</p>
                <p className="text-xs text-blue-600 mt-0.5">
                  提交时间：{task.submitted_at ? new Date(task.submitted_at).toLocaleString("zh-CN") : "—"}
                </p>
              </div>
            </div>

            {!showRejectInput ? (
              <div className="flex gap-3">
                <button
                  onClick={handleApprove}
                  className="flex-1 py-3 bg-green-600 text-white rounded-lg font-medium text-sm hover:bg-green-700 transition-colors flex items-center justify-center gap-2"
                >
                  <Check className="w-4 h-4" />
                  审批通过
                </button>
                <button
                  onClick={() => setShowRejectInput(true)}
                  className="flex-1 py-3 bg-white text-red-600 border-2 border-red-200 rounded-lg font-medium text-sm hover:bg-red-50 transition-colors flex items-center justify-center gap-2"
                >
                  <X className="w-4 h-4" />
                  驳回
                </button>
              </div>
            ) : (
              <div className="space-y-3 p-3 bg-red-50 border border-red-200 rounded-lg">
                <p className="text-sm font-medium text-red-700">填写驳回理由（必填）</p>
                <textarea
                  value={rejectReason}
                  onChange={(e) => setRejectReason(e.target.value)}
                  placeholder="请说明驳回原因..."
                  className="w-full p-2 border border-red-200 rounded-lg text-sm resize-none focus:outline-none focus:border-red-400"
                  rows={3}
                />
                <div className="flex gap-2">
                  <button
                    onClick={handleReject}
                    className="flex-1 py-2 bg-red-600 text-white rounded-lg text-sm font-medium hover:bg-red-700"
                  >
                    确认驳回
                  </button>
                  <button
                    onClick={() => { setShowRejectInput(false); setRejectReason(""); }}
                    className="px-4 py-2 bg-white text-gray-500 border border-slate-200 rounded-lg text-sm"
                  >
                    取消
                  </button>
                </div>
              </div>
            )}
          </div>
        )}

        {/* 已通过 */}
        {task.status === "APPROVED" && (
          <div className="flex items-center gap-3 p-3 bg-green-50 border border-green-200 rounded-lg">
            <Check className="w-5 h-5 text-green-500" />
            <div>
              <p className="text-sm font-medium text-green-700">已通过审批</p>
              <p className="text-xs text-green-600 mt-0.5">
                审批时间：{task.approved_at ? new Date(task.approved_at).toLocaleString("zh-CN") : "—"}
              </p>
            </div>
          </div>
        )}

        {/* 已驳回 */}
        {task.status === "REJECTED" && (
          <div className="p-3 bg-red-50 border border-red-200 rounded-lg">
            <div className="flex items-center gap-2 mb-2">
              <X className="w-5 h-5 text-red-500" />
              <p className="text-sm font-medium text-red-700">已被驳回</p>
            </div>
            {task.rejection_reason && (
              <p className="text-xs text-red-600 ml-7">驳回理由：{task.rejection_reason}</p>
            )}
          </div>
        )}

        {/* 逾期 */}
        {task.status === "OVERDUE" && (
          <div className="space-y-3">
            <div className="flex items-center gap-3 p-3 bg-red-50 border border-red-300 rounded-lg overdue-blink">
              <AlertTriangle className="w-5 h-5 text-red-500" />
              <div className="flex-1">
                <p className="text-sm font-medium text-red-700">材料已逾期！</p>
                <p className="text-xs text-red-600 mt-0.5">
                  逾期 {Math.abs(task.days_until_deadline || 0)} 天，请立即提交
                </p>
              </div>
            </div>
            <button
              onClick={handleSubmit}
              className="w-full py-3 bg-red-600 text-white rounded-lg font-medium text-sm hover:bg-red-700 transition-colors flex items-center justify-center gap-2"
            >
              <Upload className="w-4 h-4" />
              立即补交材料
            </button>
          </div>
        )}
      </div>

      {/* 知识库抽屉 */}
      <KnowledgeDrawer
        open={showKnowledge}
        onClose={() => setShowKnowledge(false)}
        query={task.task_name}
      />
    </div>
  );
}
