import React, { useEffect } from "react";
import { Link } from "react-router-dom";
import {
  FileText, Clock, AlertTriangle, Users, ChevronRight, Calendar
} from "lucide-react";
import { useWorkflowStore } from "../store/useWorkflowStore";
import StatCard from "../components/StatCard";
import StepProgress from "../components/StepProgress";
import CalendarView from "../components/CalendarView";
import TaskBadge from "../components/TaskBadge";
import { formatDate, getDeadlineColor } from "../utils/constants";

export default function DashboardPage() {
  const { tasks, instances, nodes, members, notifications, refreshOverdue } = useWorkflowStore();

  // 启动时扫描逾期
  useEffect(() => {
    refreshOverdue();
    // 每60秒扫描一次
    const interval = setInterval(refreshOverdue, 60000);
    return () => clearInterval(interval);
  }, []);

  // 统计
  const pendingTasks = tasks.filter((t) => t.status === "PENDING");
  const submittedTasks = tasks.filter((t) => t.status === "SUBMITTED");
  const overdueTasks = tasks.filter((t) => t.status === "OVERDUE");
  const activeInstances = instances.filter((i) => i.status === "IN_PROGRESS");
  const unreadNotifications = notifications.filter((n) => !n.is_read);

  const demoInstance = instances[0];
  const demoMember = members.find((m) => m.id === demoInstance?.member_id);
  const demoTasks = tasks.filter((t) => t.instance_id === demoInstance?.id);
  const demoCurrentNode = nodes.find((n) => n.id === demoInstance?.current_node_id);
  const templateNodes = nodes.filter((n) => n.template_id === demoInstance?.template_id);

  // 近期任务（按截止日期排序，取前5）
  const upcomingTasks = [...tasks]
    .filter((t) => t.status !== "APPROVED")
    .sort((a, b) => {
      const da = new Date(a.deadline || "2099-01-01").getTime();
      const db = new Date(b.deadline || "2099-01-01").getTime();
      return da - db;
    })
    .slice(0, 5);

  return (
    <div className="p-6 space-y-5 max-w-7xl mx-auto">
      {/* 页面标题 */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-gray-800">我的工作台</h1>
          <p className="text-sm text-gray-500 mt-0.5">支部工作管理台账 · 当前共 {activeInstances.length} 个进行中的流程</p>
        </div>
      </div>

      {/* 统计卡片 */}
      <div className="grid grid-cols-4 gap-4">
        <StatCard
          label="待提交材料"
          value={pendingTasks.length}
          icon={<FileText className="w-6 h-6" />}
          level="amber"
          linkTo="/tasks"
          sublabel="需尽快处理"
        />
        <StatCard
          label="待审批材料"
          value={submittedTasks.length}
          icon={<Clock className="w-6 h-6" />}
          level="blue"
          linkTo="/tasks"
          sublabel="等待上级批复"
        />
        <StatCard
          label="逾期未处理"
          value={overdueTasks.length}
          icon={<AlertTriangle className="w-6 h-6" />}
          level="red"
          linkTo="/tasks"
          sublabel="需立即处理"
        />
        <StatCard
          label="在册发展对象"
          value={activeInstances.length}
          icon={<Users className="w-6 h-6" />}
          level="green"
          linkTo="/members"
          sublabel="党建问答系统实际数据"
        />
      </div>

      {/* P0 看板核心：发展对象进度 */}
      {demoInstance && demoCurrentNode && (
        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-full bg-[#1564c3]/10 flex items-center justify-center">
                <Users className="w-5 h-5 text-[#1564c3]" />
              </div>
              <div>
                <h2 className="text-sm font-bold text-gray-800">
                  {demoMember?.name} · 发展党员进度
                </h2>
                <p className="text-xs text-gray-400 mt-0.5">
                  {demoMember?.department} · 当前节点：{demoCurrentNode.node_name}
                </p>
              </div>
            </div>
            <Link
              to={`/workflow/${demoInstance.id}`}
              className="text-xs text-[#1564c3] font-medium hover:underline flex items-center gap-1"
            >
              查看详情 <ChevronRight className="w-3 h-3" />
            </Link>
          </div>

          {/* 步骤条 */}
          <div className="py-4 px-2">
            <StepProgress
              nodes={templateNodes}
              currentOrder={demoCurrentNode.node_order}
              overdueNodeIds={demoTasks.filter((t) => t.is_overdue).map((t) => t.node_id)}
            />
          </div>

          {/* 当前节点待办 */}
          <div className="mt-4 bg-slate-50 rounded-lg p-3">
            <p className="text-xs font-semibold text-gray-500 mb-2">当前节点待办事项：</p>
            <div className="space-y-2">
              {demoTasks.map((task) => (
                <Link
                  key={task.id}
                  to={`/tasks/${task.id}`}
                  className="flex items-center gap-3 p-2 bg-white rounded-lg border border-slate-100 hover:border-[#1564c3]/30 hover:shadow-sm transition-all"
                >
                  <TaskBadge status={task.status} />
                  <span className="text-sm text-gray-700 flex-1 truncate">{task.task_name}</span>
                  <span className={`text-xs ${getDeadlineColor(task.days_until_deadline || null, task.is_overdue)}`}>
                    {task.is_overdue
                      ? `逾期 ${Math.abs(task.days_until_deadline || 0)} 天`
                      : task.deadline
                      ? `截止 ${formatDate(task.deadline)}（剩 ${task.days_until_deadline} 天）`
                      : "无截止日"}
                  </span>
                </Link>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* 底部双栏：日历 + 近期任务 */}
      <div className="grid grid-cols-2 gap-5">
        {/* 日历视图 */}
        <CalendarView tasks={tasks} onTaskClick={(t) => (window.location.href = `/tasks/${t.id}`)} />

        {/* 近期任务列表 */}
        <div className="bg-white border border-slate-200 rounded-xl p-4">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-gray-700 flex items-center gap-2">
              <Calendar className="w-4 h-4 text-[#1564c3]" />
              近期待办
            </h3>
            <Link to="/tasks" className="text-xs text-[#1564c3] hover:underline">
              查看全部
            </Link>
          </div>

          <div className="space-y-2">
            {upcomingTasks.length === 0 ? (
              <p className="text-xs text-gray-400 text-center py-8">暂无待办任务</p>
            ) : (
              upcomingTasks.map((task) => (
                <Link
                  key={task.id}
                  to={`/tasks/${task.id}`}
                  className={`flex items-center gap-3 p-2.5 rounded-lg border transition-all hover:shadow-sm ${
                    task.is_overdue
                      ? "bg-red-50 border-red-200"
                      : "bg-slate-50 border-slate-100 hover:border-[#1564c3]/30"
                  }`}
                >
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium text-gray-700 truncate">{task.task_name}</p>
                    <p className="text-[10px] text-gray-400 mt-0.5">
                      {task.member_name} · {task.node_name}
                    </p>
                  </div>
                  <div className="flex flex-col items-end gap-1">
                    <TaskBadge status={task.status} />
                    <span className={`text-[10px] ${getDeadlineColor(task.days_until_deadline || null, task.is_overdue)}`}>
                      {task.is_overdue
                        ? `逾期 ${Math.abs(task.days_until_deadline || 0)}天`
                        : `剩 ${task.days_until_deadline}天`}
                    </span>
                  </div>
                </Link>
              ))
            )}
          </div>
        </div>
      </div>

      {/* 数据来源声明 */}
      <div className="text-center text-[10px] text-gray-400 py-2">
        数据来源：党建问答系统实时数据库 · 管理操作直接作用于实际应用
      </div>
    </div>
  );
}
