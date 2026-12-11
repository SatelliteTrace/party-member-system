import React from "react";
import { useParams, useNavigate, Link } from "react-router-dom";
import { ArrowLeft, User, Calendar, FileText } from "lucide-react";
import { useWorkflowStore } from "../store/useWorkflowStore";
import StepProgress from "../components/StepProgress";
import TaskBadge from "../components/TaskBadge";
import { formatDate, getDeadlineColor } from "../utils/constants";

export default function WorkflowDetailPage() {
  const { instanceId } = useParams<{ instanceId: string }>();
  const navigate = useNavigate();
  const { instances, nodes, tasks, members } = useWorkflowStore();

  const iid = parseInt(instanceId || "0");
  const instance = instances.find((i) => i.id === iid);

  if (!instance) {
    return (
      <div className="p-6 text-center">
        <p className="text-gray-400">流程不存在</p>
        <Link to="/" className="text-[#1564c3] text-sm mt-2 inline-block">返回首页</Link>
      </div>
    );
  }

  const member = members.find((m) => m.id === instance.member_id);
  const currentNode = nodes.find((n) => n.id === instance.current_node_id);
  const templateNodes = nodes.filter((n) => n.template_id === instance.template_id);
  const instanceTasks = tasks.filter((t) => t.instance_id === instance.id);
  const overdueNodeIds = instanceTasks.filter((t) => t.is_overdue).map((t) => t.node_id);

  // 按节点分组任务
  const tasksByNode = templateNodes.map((node) => ({
    node,
    tasks: instanceTasks.filter((t) => t.node_id === node.id),
  }));

  return (
    <div className="p-6 max-w-4xl mx-auto space-y-4">
      {/* 返回 */}
      <button
        onClick={() => navigate(-1)}
        className="flex items-center gap-1.5 text-sm text-gray-500 hover:text-[#1564c3]"
      >
        <ArrowLeft className="w-4 h-4" />
        返回
      </button>

      {/* 人员信息 */}
      <div className="bg-white border border-slate-200 rounded-xl p-5">
        <div className="flex items-center gap-4">
          <div className="w-12 h-12 rounded-full bg-[#1564c3]/10 flex items-center justify-center">
            <User className="w-6 h-6 text-[#1564c3]" />
          </div>
          <div className="flex-1">
            <h1 className="text-lg font-bold text-gray-800">{member?.name}</h1>
            <p className="text-xs text-gray-400 mt-0.5">
              {member?.department} · 数据来源：{member?.source_system === "xlsx_import" ? "党员信息表导入" : "系统建档"}
            </p>
          </div>
          <div className="text-right">
            <p className="text-xs text-gray-400">流程状态</p>
            <span className={`text-sm font-bold ${instance.status === "COMPLETED" ? "text-green-600" : "text-[#1564c3]"}`}>
              {instance.status === "COMPLETED" ? "已完成" : "进行中"}
            </span>
          </div>
        </div>
      </div>

      {/* 进度步骤条 */}
      {currentNode && (
        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <h3 className="text-sm font-semibold text-gray-700 mb-4">发展党员流程进度</h3>
          <div className="py-3">
            <StepProgress
              nodes={templateNodes}
              currentOrder={currentNode.node_order}
              overdueNodeIds={overdueNodeIds}
            />
          </div>
        </div>
      )}

      {/* 各节点任务详情 */}
      <div className="space-y-3">
        {tasksByNode.map(({ node, tasks }) => (
          <div key={node.id} className="bg-white border border-slate-200 rounded-xl p-4">
            <div className="flex items-center gap-2 mb-3">
              <span className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold ${
                node.node_order < (currentNode?.node_order || 0)
                  ? "bg-green-100 text-green-600"
                  : node.node_order === (currentNode?.node_order || 0)
                  ? "bg-[#1564c3] text-white"
                  : "bg-gray-100 text-gray-400"
              }`}>
                {node.node_order}
              </span>
              <h4 className="text-sm font-semibold text-gray-700">{node.node_name}</h4>
              {node.node_order === currentNode?.node_order && (
                <span className="text-[10px] text-[#1564c3] font-bold">● 当前节点</span>
              )}
            </div>

            {tasks.length === 0 ? (
              <p className="text-xs text-gray-400 ml-8">暂无任务</p>
            ) : (
              <div className="space-y-1.5 ml-8">
                {tasks.map((task) => (
                  <Link
                    key={task.id}
                    to={`/tasks/${task.id}`}
                    className="flex items-center gap-3 p-2 rounded-lg hover:bg-slate-50 transition-colors"
                  >
                    <TaskBadge status={task.status} />
                    <span className="text-sm text-gray-700 flex-1 truncate">{task.task_name}</span>
                    <span className={`text-xs ${getDeadlineColor(task.days_until_deadline || null, task.is_overdue)}`}>
                      {task.deadline ? formatDate(task.deadline) : "—"}
                    </span>
                  </Link>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
