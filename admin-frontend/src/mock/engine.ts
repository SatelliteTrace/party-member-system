// ==================== 状态机引擎（复刻后端 workflow_engine.py 逻辑） ====================

import type { TaskItem, WorkflowInstance, WorkflowNode, TaskStatus } from "../types";

/**
 * 提交任务：PENDING → SUBMITTED
 */
export function submitTask(tasks: TaskItem[], taskId: number): TaskItem[] {
  return tasks.map((t) => {
    if (t.id === taskId && t.status === "PENDING") {
      return {
        ...t,
        status: "SUBMITTED" as TaskStatus,
        submitted_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
      };
    }
    return t;
  });
}

/**
 * 审批通过：SUBMITTED → APPROVED
 * 如果该节点所有任务都已 APPROVED，返回需要推进的 instance_id
 */
export function approveTask(
  tasks: TaskItem[],
  taskId: number
): { tasks: TaskItem[]; shouldAdvance: boolean; instanceId?: number; nodeId?: number } {
  let targetTask: TaskItem | undefined;
  const newTasks = tasks.map((t) => {
    if (t.id === taskId && t.status === "SUBMITTED") {
      targetTask = t;
      return {
        ...t,
        status: "APPROVED" as TaskStatus,
        approved_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
      };
    }
    return t;
  });

  if (!targetTask) {
    return { tasks, shouldAdvance: false };
  }

  // 检查同节点的所有任务是否都已 APPROVED
  const sameNodeTasks = newTasks.filter(
    (t) => t.instance_id === targetTask!.instance_id && t.node_id === targetTask!.node_id
  );
  const allApproved = sameNodeTasks.length > 0 && sameNodeTasks.every((t) => t.status === "APPROVED");

  return {
    tasks: newTasks,
    shouldAdvance: allApproved,
    instanceId: targetTask.instance_id,
    nodeId: targetTask.node_id,
  };
}

/**
 * 驳回：SUBMITTED → REJECTED
 */
export function rejectTask(
  tasks: TaskItem[],
  taskId: number,
  reason: string
): TaskItem[] {
  return tasks.map((t) => {
    if (t.id === taskId && t.status === "SUBMITTED") {
      return {
        ...t,
        status: "REJECTED" as TaskStatus,
        rejection_reason: reason,
        updated_at: new Date().toISOString(),
      };
    }
    return t;
  });
}

/**
 * 推进流程实例到下一节点，并自动创建下一节点的任务
 */
export function advanceInstance(
  instances: WorkflowInstance[],
  tasks: TaskItem[],
  nodes: WorkflowNode[],
  instanceId: number,
  currentNodeId: number
): {
  instances: WorkflowInstance[];
  newTasks: TaskItem[];
  nextNode?: WorkflowNode;
} {
  const currentNode = nodes.find((n) => n.id === currentNodeId);
  if (!currentNode) {
    return { instances, newTasks: [], nextNode: undefined };
  }

  // 找下一节点
  const nextNode = nodes
    .filter((n) => n.template_id === currentNode.template_id)
    .sort((a, b) => a.node_order - b.node_order)
    .find((n) => n.node_order > currentNode.node_order);

  if (!nextNode) {
    // 没有下一节点，流程完成
    const newInstances = instances.map((i) =>
      i.id === instanceId
        ? {
            ...i,
            status: "COMPLETED",
            completed_at: new Date().toISOString(),
            current_node_name: "已完成",
            progress_percentage: 100,
            updated_at: new Date().toISOString(),
          }
        : i
    );
    return { instances: newInstances, newTasks: [], nextNode: undefined };
  }

  // 推进到下一节点
  const newInstances = instances.map((i) =>
    i.id === instanceId
      ? {
          ...i,
          current_node_id: nextNode.id,
          current_node_name: nextNode.node_name,
          progress_percentage: Math.round(((nextNode.node_order - 1) / nodes.length) * 100),
          updated_at: new Date().toISOString(),
        }
      : i
  );

  // 自动创建下一节点的任务（按 task_template）
  const newTasks = createTasksFromTemplate(nextNode, instanceId, tasks);

  return { instances: newInstances, newTasks, nextNode };
}

/**
 * 根据 task_template JSON 创建任务
 */
function createTasksFromTemplate(
  node: WorkflowNode,
  instanceId: number,
  existingTasks: TaskItem[]
): TaskItem[] {
  if (!node.task_template) return [];

  let templates: Array<{ task_name: string; task_type: string }> = [];
  try {
    templates = JSON.parse(node.task_template);
  } catch {
    return [];
  }

  // 计算新任务 ID（取现有最大 ID + 1）
  const maxId = existingTasks.reduce((max, t) => Math.max(max, t.id), 0);
  const now = new Date().toISOString();

  // 截止日期 = 当前日期 + warning_days
  const deadline = new Date();
  deadline.setDate(deadline.getDate() + node.warning_days + 20); // 给20+warning_days天

  return templates.map((tpl, idx) => ({
    id: maxId + idx + 1,
    instance_id: instanceId,
    node_id: node.id,
    task_name: tpl.task_name,
    task_type: tpl.task_type,
    assigned_role: "branch_officer",
    status: "PENDING" as TaskStatus,
    deadline: deadline.toISOString().split("T")[0],
    is_overdue: false,
    days_until_deadline: node.warning_days + 20,
    member_name: "", // 由调用方填充
    node_name: node.node_name,
    created_at: now,
    updated_at: now,
  }));
}

/**
 * 逾期检测：扫描所有任务，deadline < now 且非 APPROVED → OVERDUE
 * 返回新检测到的逾期任务 ID 列表
 */
export function refreshOverdue(tasks: TaskItem[]): {
  tasks: TaskItem[];
  newOverdueIds: number[];
} {
  const now = new Date();
  const newOverdueIds: number[] = [];

  const newTasks = tasks.map((t) => {
    if (t.is_overdue || t.status === "APPROVED") return t;

    if (t.deadline) {
      const deadline = new Date(t.deadline);
      if (deadline < now && (t.status === "PENDING" || t.status === "SUBMITTED")) {
        newOverdueIds.push(t.id);
        return {
          ...t,
          status: "OVERDUE" as TaskStatus,
          is_overdue: true,
          days_until_deadline: Math.ceil((deadline.getTime() - now.getTime()) / (1000 * 60 * 60 * 24)),
          updated_at: now.toISOString(),
        };
      }
    }
    return t;
  });

  return { tasks: newTasks, newOverdueIds };
}
