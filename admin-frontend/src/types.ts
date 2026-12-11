// ==================== 工作流管理台账系统类型 ====================
// （从 frontend/src/types.ts 复制工作流相关类型）

/** 流程模板 */
export interface WorkflowTemplate {
  id: number;
  name: string;
  description?: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  node_count: number;
}

/** 流程节点 */
export interface WorkflowNode {
  id: number;
  template_id: number;
  node_code: string;
  node_name: string;
  node_order: number;
  auto_create_task: boolean;
  task_template?: string;
  warning_days: number;
  max_duration?: number;
  created_at: string;
  updated_at: string;
}

/** 党员/发展对象 */
export interface PartyMember {
  id: number;
  name: string;
  gender?: string;
  birth_date?: string;
  join_date?: string;
  member_type: string;
  current_stage?: string;
  phone?: string;
  email?: string;
  department?: string;
  source_system: string;
  created_at: string;
  updated_at: string;
  active_instance_id?: number;
}

/** 流程实例 */
export interface WorkflowInstance {
  id: number;
  member_id: number;
  template_id: number;
  current_node_id: number;
  status: string;
  started_at: string;
  completed_at?: string;
  created_at: string;
  updated_at: string;
  member_name?: string;
  template_name?: string;
  current_node_name?: string;
  progress_percentage?: number;
  tasks?: TaskItem[];
  node_history?: any[];
}

/** 任务状态 */
export type TaskStatus = "PENDING" | "SUBMITTED" | "APPROVED" | "REJECTED" | "OVERDUE";

/** 待办任务 */
export interface TaskItem {
  id: number;
  instance_id: number;
  node_id: number;
  task_name: string;
  task_type: string;
  assigned_to?: number;
  assigned_role?: string;
  status: TaskStatus;
  submitted_at?: string;
  approved_at?: string;
  approved_by?: number;
  rejection_reason?: string;
  deadline?: string;
  is_overdue: boolean;
  material_file_id?: string;
  created_at: string;
  updated_at: string;
  member_name?: string;
  node_name?: string;
  days_until_deadline?: number;
}

/** 通知 */
export interface Notification {
  id: number;
  recipient_id: number;
  sender_id?: number;
  type: string;
  title: string;
  content?: string;
  related_type?: string;
  related_id?: number;
  is_read: boolean;
  read_at?: string;
  created_at: string;
}

/** 工作台统计数据 */
export interface DashboardStats {
  pending_tasks: number;
  pending_approvals: number;
  overdue_tasks: number;
  active_instances: number;
}

/** 流程进度 */
export interface WorkflowProgress {
  instance_id: number;
  member_name: string;
  template_name: string;
  current_node_name: string;
  progress_percentage: number;
  status: string;
  upcoming_deadline?: string;
  overdue_count: number;
}

/** 用户信息 */
export interface UserProfile {
  id: number;
  username: string;
  role: "admin" | "user";
  is_active: boolean;
  created_at: string;
  display_name?: string;
}

/** Toast 通知（前端推送弹窗） */
export interface ToastNotification {
  id: string;
  type: "DEADLINE_WARNING" | "NODE_ADVANCED" | "TASK_APPROVED" | "TASK_REJECTED" | "OVERDUE_ALERT" | "TASK_SUBMITTED";
  title: string;
  content: string;
  related_id?: number;
  created_at: string;
}
