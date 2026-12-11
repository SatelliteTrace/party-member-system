import { create } from "zustand";
import type { WorkflowTemplate, WorkflowNode, PartyMember, WorkflowInstance, TaskItem, Notification, ToastNotification } from "../types";
import { actOnTask, getAdminSnapshot, markAdminNotificationRead, markAllAdminNotificationsRead } from "../utils/api";

interface WorkflowStore {
  templates: WorkflowTemplate[]; nodes: WorkflowNode[]; members: PartyMember[];
  instances: WorkflowInstance[]; tasks: TaskItem[]; notifications: Notification[];
  toasts: ToastNotification[]; loading: boolean; error: string | null;
  refresh: () => Promise<void>;
  submitTask: (id: number) => Promise<void>;
  approveTask: (id: number) => Promise<void>;
  rejectTask: (id: number, reason: string) => Promise<void>;
  refreshOverdue: () => void;
  pushToast: (toast: Omit<ToastNotification, "id" | "created_at">) => void;
  dismissToast: (id: string) => void;
  markNotificationRead: (id: number) => Promise<void>;
  markAllNotificationsRead: () => Promise<void>;
}

export const useWorkflowStore = create<WorkflowStore>((set, get) => ({
  templates: [], nodes: [], members: [], instances: [], tasks: [], notifications: [], toasts: [], loading: false, error: null,
  refresh: async () => {
    set({ loading: true, error: null });
    try { const data = await getAdminSnapshot(); set({ ...data, loading: false }); }
    catch (e: any) { set({ loading: false, error: e.message || "真实数据加载失败" }); }
  },
  submitTask: async (id) => { await actOnTask(id, "submit"); get().pushToast({ type: "TASK_SUBMITTED", title: "任务已提交", content: "数据库状态已更新", related_id: id }); await get().refresh(); },
  approveTask: async (id) => { await actOnTask(id, "approve"); get().pushToast({ type: "TASK_APPROVED", title: "审批通过", content: "审批结果及流程进度已写入数据库", related_id: id }); await get().refresh(); },
  rejectTask: async (id, reason) => { await actOnTask(id, "reject", reason); get().pushToast({ type: "TASK_REJECTED", title: "任务已驳回", content: reason, related_id: id }); await get().refresh(); },
  refreshOverdue: () => { void get().refresh(); },
  pushToast: (toast) => {
    const id = `toast_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
    set((s) => ({ toasts: [...s.toasts, { ...toast, id, created_at: new Date().toISOString() }] }));
    setTimeout(() => get().dismissToast(id), 4000);
  },
  dismissToast: (id) => set((s) => ({ toasts: s.toasts.filter((x) => x.id !== id) })),
  markNotificationRead: async (id) => { await markAdminNotificationRead(id); await get().refresh(); },
  markAllNotificationsRead: async () => { await markAllAdminNotificationsRead(); await get().refresh(); },
}));
