export interface Source {
  source: "ima" | "obsidian" | "web" | "file";
  title: string;
  url: string | null;
}

export interface FileAttachment {
  id: string;
  original_name: string;
  file_type: "pdf" | "docx" | "doc" | "txt" | "markdown" | "image" | "unknown";
  size: number;
  created_at: string;
}

export interface Message {
  id: number;
  role: "user" | "assistant" | "system";
  content: string;
  meta: {
    file_ids?: string[];
    sources?: Source[];
    /** 自测题数据（当 role=assistant 且为 quiz 消息时存在） */
    quiz?: QuizData;
  } | null;
  created_at: string;
}

/** 自测题数据 */
export interface QuizData {
  topic: string;
  count: number;
  questions: QuizQuestion[];
  sources: { title: string; url: string; source?: string }[];
  error?: string;
}

/** 自测题题目 */
export interface QuizQuestion {
  id: number;
  question: string;
  options: string[]; // ["A. ...", "B. ...", "C. ...", "D. ..."]
  answer: string; // "A" | "B" | "C" | "D"
  explanation: string;
  sources: { title: string; url: string }[];
}

/** 思考过程文本（流式时单独展示，不入库） */
export interface ReasoningText {
  text: string;
}

export interface Session {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface UserProfile {
  id: number;
  student_id: string;  // 学号（唯一编码，不可修改）
  username: string;
  role: "admin" | "user";
  is_active: boolean;
  created_at: string;
  name?: string;
  school?: string;
  avatar?: string;
  display_name?: string;
  party_member_profile?: PartyMemberProfile;
}

/** 政治面貌枚举 */
export type PoliticalStatus =
  | "群众"
  | "共青团员"
  | "入党申请人"
  | "入党积极分子"
  | "发展对象"
  | "预备党员"
  | "正式党员";

/** 党员个人档案 */
export interface PartyMemberProfile {
  id: number;
  user_id: number;
  // 学生基本信息
  student_id: string;
  department: string;
  major_class: string;
  enrollment_date: string | null;
  // 人口统计
  gender: string;
  ethnicity: string;
  birth_date: string | null;
  hometown: string;
  phone: string;
  email: string;
  // 政治面貌
  political_status: PoliticalStatus;
  // 党员发展时间线
  application_date: string | null;
  tuanya_tuiyou_date: string | null;
  activist_date: string | null;
  activist_training_date: string | null;
  development_date: string | null;
  preparatory_date: string | null;
  full_member_date: string | null;
  // 组织关系
  party_branch: string;
  introducer: string;
  // 时间戳
  created_at: string | null;
  updated_at: string | null;
}

export interface KnowledgeSource {
  ima: {
    configured: boolean;
    kb_id: string;
  };
  obsidian: {
    configured: boolean;
    vault_path: string;
    note_count?: number;
  };
  web_search: {
    domains: string[];
  };
}

export interface DeepSeekKeyItem {
  id: number;
  key_name: string;
  api_key_display: string;
  base_url: string;
  is_active: boolean;
  created_at: string;
}

export interface DeepSeekPoolStatus {
  configured_keys: number;
  keys: Array<{
    fingerprint: string;
    in_flight: number;
    failures: number;
    cooldown_seconds: number;
    last_error: string;
  }>;
  limits: {
    total: number;
    interactive: number;
    review: number;
    per_key: number;
  };
}

export interface ImaConfig {
  id: number;
  client_id: string;
  api_key_display: string;
  kb_id: string;
  configured: boolean;
}

export interface ModelOption {
  id: string;
  name: string;
  desc: string;
  icon: string;
}

export interface ObsidianConfig {
  configured: boolean;
  vault_path: string;
  note_count: number;
}

export interface SystemSettings {
  deepseek_keys: DeepSeekKeyItem[];
  ima: ImaConfig | null;
  obsidian: ObsidianConfig | null;
  knowledge_sources?: {
    ima_enabled: boolean;
    obsidian_enabled: boolean;
  };
  models: ModelOption[];
}

export type ChatModel = "deepseek-v4-flash" | "deepseek-v4-pro";

// ==================== 工作流管理台账系统类型 ====================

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
  // 关联数据
  member_name?: string;
  template_name?: string;
  current_node_name?: string;
  progress_percentage?: number;
  // 详情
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
  // 关联数据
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

/** 任务提交请求 */
export interface TaskSubmitRequest {
  material_file_id?: string;
  comment?: string;
}

/** 任务审批请求 */
export interface TaskApproveRequest {
  comment?: string;
}

/** 任务驳回请求 */
export interface TaskRejectRequest {
  reason: string;
}

