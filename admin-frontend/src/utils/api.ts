/**
 * admin-frontend API 封装层
 *
 * 对接后端真实数据库（通过 Vite proxy 转发到 http://127.0.0.1:8888）。
 * Token 存在 localStorage，键名与 frontend 保持一致（access_token）。
 */

const TOKEN_KEY = "admin_access_token";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
  localStorage.removeItem(TOKEN_KEY);
}

function getHeaders(): Record<string, string> {
  const token = getToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

function getJsonHeaders(): Record<string, string> {
  return { "Content-Type": "application/json", ...getHeaders() };
}

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, options);
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
    if (res.status === 401 && url !== "/api/auth/admin/login") {
      clearToken();
      window.dispatchEvent(new Event("admin-auth-expired"));
    }
    throw new Error(err.detail || `请求失败: ${res.status}`);
  }
  return res.json();
}

export async function getAdminSnapshot() {
  return request<any>("/api/admin/console/snapshot", { headers: getHeaders() });
}

export interface DeepSeekUserUsage {
  user_id: number | null;
  student_id: string;
  display_name: string;
  calls: number;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  last_used_at: string | null;
}

export interface DeepSeekUsageResponse {
  period_hours: number;
  summary: { calls: number; prompt_tokens: number; completion_tokens: number; total_tokens: number; cache_hit_tokens: number; cache_miss_tokens: number };
  by_feature: { feature: string; calls: number; prompt_tokens: number; completion_tokens: number; total_tokens: number }[];
  by_user: DeepSeekUserUsage[];
  records: Array<{
    id: number; created_at: string; user_id: number | null; feature: string; workload: string; model: string;
    key_fingerprint: string; prompt_tokens: number; completion_tokens: number; total_tokens: number;
    cache_hit_tokens: number; duration_ms: number;
  }>;
  historical: {
    summary: { calls: number; total_tokens: number; amount_cny: number; invoice_amount_cny: number; unreconciled_amount_cny: number };
    months: Array<{ period_start: string; period_end: string; request_count: number; total_tokens: number; amount_cny: number; source_type: string; source_note: string }>;
    models: Array<{ period_start: string; period_end: string; model: string; request_count: number; total_tokens: number }>;
    attribution: string;
  };
}

export async function getDeepSeekUsage(hours = 720): Promise<DeepSeekUsageResponse> {
  return request<DeepSeekUsageResponse>(`/api/admin/usage/deepseek?hours=${hours}&limit=500`, {
    headers: getHeaders(),
  });
}

export async function actOnTask(taskId: number, action: "submit" | "approve" | "reject", reason?: string) {
  return request<{ detail: string }>(`/api/admin/console/tasks/${taskId}/${action}`, {
    method: "POST", headers: getJsonHeaders(), body: JSON.stringify(reason ? { reason } : {}),
  });
}

export async function markAdminNotificationRead(id: number) {
  return request(`/api/admin/console/notifications/${id}/read`, { method: "PUT", headers: getHeaders() });
}

export async function markAllAdminNotificationsRead() {
  return request("/api/admin/console/notifications/read-all", { method: "PUT", headers: getHeaders() });
}

// ==================== 认证 ====================

export interface LoginResponse {
  access_token: string;
  role: string;
  student_id: string;
  username: string;
}

export async function login(studentId: string, password: string): Promise<LoginResponse> {
  const data = await request<LoginResponse>("/api/auth/admin/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ student_id: studentId, password }),
  });
  if (data.role !== "admin") {
    throw new Error("该账号不是管理员，无法登录管理端");
  }
  setToken(data.access_token);
  return data;
}

// ==================== 党员档案管理 ====================

export interface UserInfo {
  id: number;
  student_id: string;
  username: string;
  display_name: string;
  role: string;
  is_active: boolean;
  avatar: string;
  created_at: string | null;
}

export interface PartyMemberProfileData {
  id: number;
  user_id: number;
  student_id: string;
  department: string;
  major_class: string;
  enrollment_date: string | null;
  gender: string;
  ethnicity: string;
  birth_date: string | null;
  hometown: string;
  phone: string;
  email: string;
  political_status: string;
  application_date: string | null;
  tuanya_tuiyou_date: string | null;
  activist_date: string | null;
  activist_training_date: string | null;
  development_date: string | null;
  preparatory_date: string | null;
  full_member_date: string | null;
  party_branch: string;
  introducer: string;
  created_at: string | null;
  updated_at: string | null;
}

export interface UserProfilePair {
  user: UserInfo;
  profile: PartyMemberProfileData | null;
}

/** 获取所有用户 + 党员档案 */
export async function getAllProfiles(): Promise<UserProfilePair[]> {
  return request<UserProfilePair[]>("/api/profile/all", {
    headers: getHeaders(),
  });
}

/** 管理员更新指定用户的党员档案 */
export async function updateUserProfile(
  userId: number,
  data: Partial<PartyMemberProfileData>
): Promise<PartyMemberProfileData> {
  return request<PartyMemberProfileData>(`/api/profile/party-member/${userId}`, {
    method: "PUT",
    headers: getJsonHeaders(),
    body: JSON.stringify(data),
  });
}

export interface MemberImportRow {
  row: number;
  student_id: string;
  name: string;
  party_branch: string;
  phone: string;
  development_date: string | null;
  errors: string[];
}

export interface MemberImportPreview {
  sheet: string;
  header_row: number | null;
  rows: MemberImportRow[];
  valid_count: number;
  invalid_count: number;
  errors: string[];
}

export async function previewMemberImport(file: File): Promise<MemberImportPreview> {
  const form = new FormData();
  form.append("file", file);
  return request<MemberImportPreview>("/api/admin/members/import/preview", {
    method: "POST",
    headers: getHeaders(),
    body: form,
  });
}

export async function commitMemberImport(file: File, createWorkflows = true) {
  const form = new FormData();
  form.append("file", file);
  form.append("create_workflows", String(createWorkflows));
  return request<{ created_count: number }>("/api/admin/members/import/commit", {
    method: "POST",
    headers: getHeaders(),
    body: form,
  });
}
