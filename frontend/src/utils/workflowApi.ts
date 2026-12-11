/**
 * 工作流管理台账系统 - API工具函数
 * 
 * 封装所有后端API调用，提供类型安全的接口
 */

const getHeaders = () => {
  const token = localStorage.getItem("access_token");
  return token ? { "Authorization": `Bearer ${token}` } : {};
};

// ==================== 类型导入 ====================
import type {
  WorkflowTemplate,
  WorkflowNode,
  PartyMember,
  WorkflowInstance,
  TaskItem,
  Notification,
  DashboardStats,
  TaskSubmitRequest,
  TaskApproveRequest,
  TaskRejectRequest,
} from "../types";

// ==================== 流程模板 API ====================

export async function listWorkflowTemplates(): Promise<WorkflowTemplate[]> {
  const res = await fetch("/api/workflow/templates", {
    headers: getHeaders(),
  });
  if (!res.ok) throw new Error("获取流程模板失败");
  return res.json();
}

export async function createWorkflowTemplate(data: Partial<WorkflowTemplate>): Promise<WorkflowTemplate> {
  const res = await fetch("/api/workflow/templates", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...getHeaders(),
    },
    body: JSON.stringify(data),
  });
  if (!res.ok) {
    const error = await res.json();
    throw new Error(error.detail || "创建流程模板失败");
  }
  return res.json();
}

export async function listTemplateNodes(templateId: number): Promise<WorkflowNode[]> {
  const res = await fetch(`/api/workflow/templates/${templateId}/nodes`, {
    headers: getHeaders(),
  });
  if (!res.ok) throw new Error("获取节点配置失败");
  return res.json();
}

// ==================== 流程实例 API ====================

export async function createWorkflowInstance(data: {
  member_id: number;
  template_id: number;
  current_node_id?: number;
}): Promise<WorkflowInstance> {
  const res = await fetch("/api/workflow/instances", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...getHeaders(),
    },
    body: JSON.stringify(data),
  });
  if (!res.ok) {
    const error = await res.json();
    throw new Error(error.detail || "创建流程实例失败");
  }
  return res.json();
}

export async function getWorkflowInstance(instanceId: number): Promise<WorkflowInstance> {
  const res = await fetch(`/api/workflow/instances/${instanceId}`, {
    headers: getHeaders(),
  });
  if (!res.ok) throw new Error("获取流程实例失败");
  return res.json();
}

export async function listWorkflowInstances(params?: {
  member_id?: number;
  status?: string;
  skip?: number;
  limit?: number;
}): Promise<WorkflowInstance[]> {
  const query = new URLSearchParams();
  if (params?.member_id) query.set("member_id", params.member_id.toString());
  if (params?.status) query.set("status", params.status);
  if (params?.skip) query.set("skip", params.skip.toString());
  if (params?.limit) query.set("limit", params.limit.toString());

  const res = await fetch(`/api/workflow/instances?${query.toString()}`, {
    headers: getHeaders(),
  });
  if (!res.ok) throw new Error("获取流程实例列表失败");
  return res.json();
}

export async function advanceWorkflowInstance(
  instanceId: number,
  action: string,
  comment?: string
): Promise<{ success: boolean; message: string; current_node?: string }> {
  const res = await fetch(`/api/workflow/instances/${instanceId}/advance`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...getHeaders(),
    },
    body: JSON.stringify({ action, comment }),
  });
  if (!res.ok) {
    const error = await res.json();
    throw new Error(error.detail || "推进流程失败");
  }
  return res.json();
}

// ==================== 待办任务 API ====================

export async function listMyTasks(params?: {
  status?: string;
  skip?: number;
  limit?: number;
}): Promise<TaskItem[]> {
  const query = new URLSearchParams();
  if (params?.status) query.set("status", params.status);
  if (params?.skip) query.set("skip", params.skip.toString());
  if (params?.limit) query.set("limit", params.limit.toString());

  const res = await fetch(`/api/tasks/my-tasks?${query.toString()}`, {
    headers: getHeaders(),
  });
  if (!res.ok) throw new Error("获取待办任务失败");
  return res.json();
}

export async function listPendingApprovals(params?: {
  skip?: number;
  limit?: number;
}): Promise<TaskItem[]> {
  const query = new URLSearchParams();
  if (params?.skip) query.set("skip", params.skip.toString());
  if (params?.limit) query.set("limit", params.limit.toString());

  const res = await fetch(`/api/tasks/pending-approval?${query.toString()}`, {
    headers: getHeaders(),
  });
  if (!res.ok) throw new Error("获取待审批任务失败");
  return res.json();
}

export async function getTask(taskId: number): Promise<TaskItem> {
  const res = await fetch(`/api/tasks/${taskId}`, {
    headers: getHeaders(),
  });
  if (!res.ok) throw new Error("获取任务详情失败");
  return res.json();
}

export async function submitTask(taskId: number, data: TaskSubmitRequest): Promise<TaskItem> {
  const res = await fetch(`/api/tasks/${taskId}/submit`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...getHeaders(),
    },
    body: JSON.stringify(data),
  });
  if (!res.ok) {
    const error = await res.json();
    throw new Error(error.detail || "提交任务失败");
  }
  return res.json();
}

export async function approveTask(taskId: number, data: TaskApproveRequest): Promise<TaskItem> {
  const res = await fetch(`/api/tasks/${taskId}/approve`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...getHeaders(),
    },
    body: JSON.stringify(data),
  });
  if (!res.ok) {
    const error = await res.json();
    throw new Error(error.detail || "审批通过失败");
  }
  return res.json();
}

export async function rejectTask(taskId: number, data: TaskRejectRequest): Promise<TaskItem> {
  const res = await fetch(`/api/tasks/${taskId}/reject`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...getHeaders(),
    },
    body: JSON.stringify(data),
  });
  if (!res.ok) {
    const error = await res.json();
    throw new Error(error.detail || "审批驳回失败");
  }
  return res.json();
}

export async function getTaskHistory(taskId: number): Promise<any> {
  const res = await fetch(`/api/tasks/${taskId}/history`, {
    headers: getHeaders(),
  });
  if (!res.ok) throw new Error("获取任务历史失败");
  return res.json();
}

// ==================== 通知 API ====================

export async function listNotifications(params?: {
  is_read?: boolean;
  skip?: number;
  limit?: number;
}): Promise<Notification[]> {
  const query = new URLSearchParams();
  if (params?.is_read !== undefined) query.set("is_read", params.is_read.toString());
  if (params?.skip) query.set("skip", params.skip.toString());
  if (params?.limit) query.set("limit", params.limit.toString());

  const res = await fetch(`/api/notifications/?${query.toString()}`, {
    headers: getHeaders(),
  });
  if (!res.ok) throw new Error("获取通知列表失败");
  return res.json();
}

export async function getUnreadNotificationCount(): Promise<number> {
  const res = await fetch("/api/notifications/unread-count", {
    headers: getHeaders(),
  });
  if (!res.ok) throw new Error("获取未读通知数量失败");
  const data = await res.json();
  return data.unread_count;
}

export async function markNotificationAsRead(notificationId: number): Promise<Notification> {
  const res = await fetch(`/api/notifications/${notificationId}/read`, {
    method: "PUT",
    headers: getHeaders(),
  });
  if (!res.ok) {
    const error = await res.json();
    throw new Error(error.detail || "标记已读失败");
  }
  return res.json();
}

export async function markAllNotificationsAsRead(): Promise<void> {
  const res = await fetch("/api/notifications/read-all", {
    method: "PUT",
    headers: getHeaders(),
  });
  if (!res.ok) {
    const error = await res.json();
    throw new Error(error.detail || "全部标记已读失败");
  }
}

// ==================== 仪表盘 API ====================

export async function getDashboardStats(): Promise<DashboardStats> {
  const res = await fetch("/api/workflow/dashboard/stats", {
    headers: getHeaders(),
  });
  if (!res.ok) throw new Error("获取工作台统计数据失败");
  return res.json();
}

// ==================== 党员管理 API ====================

export async function listPartyMembers(params?: {
  member_type?: string;
  department?: string;
  skip?: number;
  limit?: number;
}): Promise<PartyMember[]> {
  const query = new URLSearchParams();
  if (params?.member_type) query.set("member_type", params.member_type);
  if (params?.department) query.set("department", params.department);
  if (params?.skip) query.set("skip", params.skip.toString());
  if (params?.limit) query.set("limit", params.limit.toString());

  const res = await fetch(`/api/workflow/members?${query.toString()}`, {
    headers: getHeaders(),
  });
  if (!res.ok) throw new Error("获取党员列表失败");
  return res.json();
}

export async function createPartyMember(data: Partial<PartyMember>): Promise<PartyMember> {
  const res = await fetch("/api/workflow/members", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...getHeaders(),
    },
    body: JSON.stringify(data),
  });
  if (!res.ok) {
    const error = await res.json();
    throw new Error(error.detail || "创建党员失败");
  }
  return res.json();
}
