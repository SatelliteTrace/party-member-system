# 知识库问答机器人 · 前端对接 API 文档

> 版本：v1.0.0 ｜ 更新日期：2026-06-23
> 后端框架：FastAPI ｜ 在线调试：http://127.0.0.1:8000/docs

---

## 目录

- [1. 概述](#1-概述)
- [2. 鉴权机制](#2-鉴权机制)
- [3. 通用约定](#3-通用约定)
- [4. 数据模型](#4-数据模型)
- [5. 认证接口](#5-认证接口)
- [6. 用户管理接口](#6-用户管理接口)
- [7. 对话接口](#7-对话接口)
- [8. 知识库接口](#8-知识库接口)
- [9. 文件上传接口](#9-文件上传接口)
- [10. SSE 流式对话详解](#10-sse-流式对话详解)
- [11. 前端对接完整示例](#11-前端对接完整示例)
- [12. 错误码参考](#12-错误码参考)

---

## 1. 概述

| 项目 | 值 |
|---|---|
| Base URL | `http://127.0.0.1:8000`（开发）／ `https://your-domain.com`（生产） |
| API 前缀 | 所有接口均以 `/api` 开头 |
| 数据格式 | JSON（`Content-Type: application/json`），文件上传除外 |
| 字符编码 | UTF-8 |
| 认证方式 | JWT Bearer Token |
| 在线文档 | `/docs`（Swagger UI）｜ `/openapi.json`（OpenAPI 规范） |

### 接口总览

| 模块 | 方法 | 路径 | 鉴权 | 说明 |
|---|---|---|---|---|
| 认证 | POST | `/api/auth/register` | 无 | 注册 |
| 认证 | POST | `/api/auth/login` | 无 | 登录 |
| 认证 | GET | `/api/auth/me` | ✅ | 当前用户信息 |
| 用户 | GET | `/api/users` | 管理员 | 用户列表 |
| 用户 | POST | `/api/users` | 管理员 | 创建用户 |
| 用户 | PUT | `/api/users/{id}` | 自己/管理员 | 修改用户 |
| 用户 | DELETE | `/api/users/{id}` | 自己/管理员 | 删除用户 |
| 对话 | POST | `/api/chat/sessions` | ✅ | 创建会话 |
| 对话 | GET | `/api/chat/sessions` | ✅ | 会话列表 |
| 对话 | DELETE | `/api/chat/sessions/{id}` | ✅ | 删除会话 |
| 对话 | GET | `/api/chat/sessions/{id}/messages` | ✅ | 历史消息 |
| 对话 | POST | `/api/chat/sessions/{id}/messages` | ✅ | **发送消息（SSE 流式）** |
| 知识库 | GET | `/api/knowledge/sources` | ✅ | 知识源状态 |
| 知识库 | GET | `/api/knowledge/search` | ✅ | 检索知识库 |
| 知识库 | POST | `/api/knowledge/obsidian/reload` | ✅ | 重载 Obsidian 索引 |
| 上传 | POST | `/api/upload/file` | ✅ | 上传文档 |
| 上传 | POST | `/api/upload/image` | ✅ | 上传图片 |
| 上传 | GET | `/api/upload/files` | ✅ | 我的文件列表 |

---

## 2. 鉴权机制

### 登录获取 Token

调用 `POST /api/auth/login`，成功后返回 `access_token`。

### 请求携带 Token

除注册/登录外，所有接口都需要在请求头携带：

```
Authorization: Bearer <access_token>
```

### Token 过期

- 默认有效期 **7 天**
- 过期后所有需鉴权接口返回 `401`
- 前端应捕获 401，清除本地 token 并跳转登录页

### 角色说明

| 角色 | 权限 |
|---|---|
| `admin` | 所有操作 + 用户管理 |
| `user` | 自己的会话/文件/对话 |

---

## 3. 通用约定

### 成功响应

- `GET`：`200 OK`
- `POST`（创建）：`201 Created`
- `PUT` / `DELETE`：`200 OK`

### 错误响应

所有错误统一格式：

```json
{
  "detail": "错误描述信息"
}
```

### 时间格式

ISO 8601，如 `"2026-06-23T10:08:41"`。

### ID 类型

| 字段 | 类型 | 说明 |
|---|---|---|
| `user.id` | number | 自增整数 |
| `session.id` | string | 32位 hex（UUID 去横线） |
| `message.id` | number | 自增整数 |
| `file.id` | string | 32位 hex |

---

## 4. 数据模型

### User（用户）

```typescript
interface User {
  id: number;
  username: string;
  role: "admin" | "user";
  is_active: boolean;
  created_at: string;  // ISO 时间
}
```

### ChatSession（会话）

```typescript
interface ChatSession {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}
```

### ChatMessage（消息）

```typescript
interface ChatMessage {
  id: number;
  role: "user" | "assistant" | "system";
  content: string;
  meta: {
    file_ids?: string[];      // user 消息：引用的文件
    sources?: SourceInfo[];   // assistant 消息：引用的知识来源
  } | null;
  created_at: string;
}

interface SourceInfo {
  source: "ima" | "obsidian" | "web" | "file";
  title: string;
  url: string | null;
}
```

### UploadedFile（上传文件）

```typescript
interface UploadedFile {
  id: string;
  original_name: string;
  file_type: "pdf" | "docx" | "doc" | "txt" | "markdown" | "image" | "unknown";
  size: number;          // 字节
  created_at: string;
}
```

### KnowledgeChunk（知识片段）

```typescript
interface KnowledgeChunk {
  source: "ima" | "obsidian" | "web" | "file";
  title: string;
  content: string;
  url: string | null;
}
```

---

## 5. 认证接口

### 5.1 注册

`POST /api/auth/register`

**权限**：无

**请求体**：
```json
{
  "username": "zhangsan",
  "password": "my password 123"
}
```

| 字段 | 类型 | 必填 | 校验规则 |
|---|---|---|---|
| username | string | 是 | 3-64 字符，唯一 |
| password | string | 是 | 6-128 字符 |

**成功响应** `201 Created`：
```json
{
  "id": 5,
  "username": "zhangsan",
  "role": "user",
  "is_active": true,
  "created_at": "2026-06-23T10:08:41"
}
```

**错误**：
| 状态码 | detail |
|---|---|
| 400 | 用户名已存在 |
| 422 | 字段校验失败（长度不足等） |

---

### 5.2 登录

`POST /api/auth/login`

**权限**：无

**请求体**：
```json
{
  "username": "admin",
  "password": "admin123456"
}
```

**成功响应** `200 OK`：
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "role": "admin",
  "username": "admin"
}
```

> 前端应将 `access_token` 存入 localStorage 或内存，后续请求携带。

**错误**：
| 状态码 | detail |
|---|---|
| 401 | 用户名或密码错误 |
| 403 | 账号已被禁用 |

---

### 5.3 获取当前用户

`GET /api/auth/me`

**权限**：✅ 已登录

**成功响应** `200 OK`：
```json
{
  "id": 1,
  "username": "admin",
  "role": "admin",
  "is_active": true,
  "created_at": "2026-06-23T10:09:25"
}
```

> 建议前端启动时调用此接口验证 token 是否有效，并获取用户信息。

---

## 6. 用户管理接口

### 6.1 用户列表

`GET /api/users`

**权限**：管理员

**成功响应** `200 OK`：
```json
[
  {
    "id": 1,
    "username": "admin",
    "role": "admin",
    "is_active": true,
    "created_at": "2026-06-23T10:09:25"
  },
  {
    "id": 2,
    "username": "zhangsan",
    "role": "user",
    "is_active": true,
    "created_at": "2026-06-23T11:00:00"
  }
]
```

**错误**：`403` 非管理员

---

### 6.2 创建用户

`POST /api/users`

**权限**：管理员

**请求体**：
```json
{
  "username": "lisi",
  "password": "lisi123456"
}
```

**成功响应** `201 Created`：返回 User 对象

**错误**：`400` 用户名已存在

---

### 6.3 修改用户

`PUT /api/users/{user_id}`

**权限**：本人 或 管理员

**路径参数**：`user_id` (number)

**请求体**（所有字段可选）：
```json
{
  "password": "newpassword123",
  "role": "admin",
  "is_active": false
}
```

| 字段 | 类型 | 说明 | 谁能改 |
|---|---|---|---|
| password | string | 新密码 | 本人或管理员 |
| role | string | `"admin"` / `"user"` | 仅管理员 |
| is_active | boolean | 启用/禁用 | 仅管理员 |

**成功响应** `200 OK`：返回更新后的 User 对象

**错误**：
| 状态码 | detail |
|---|---|
| 403 | 无权修改他人信息 |
| 404 | 用户不存在 |

---

### 6.4 删除用户

`DELETE /api/users/{user_id}`

**权限**：本人 或 管理员（不能删除当前登录的管理员自己）

**成功响应** `200 OK`：
```json
{
  "detail": "用户已删除"
}
```

**错误**：
| 状态码 | detail |
|---|---|
| 400 | 不允许删除当前登录的管理员账号 |
| 403 | 无权删除他人账号 |
| 404 | 用户不存在 |

---

## 7. 对话接口

### 7.1 创建会话

`POST /api/chat/sessions`

**权限**：✅ 已登录

**请求体**：
```json
{
  "title": "关于党章的提问"
}
```

| 字段 | 类型 | 必填 | 默认 |
|---|---|---|---|
| title | string | 否 | `"新对话"` |

> 首条消息发送后，系统会自动用消息内容前24字符更新会话标题。

**成功响应** `201 Created`：
```json
{
  "id": "0243437239764db1b7758dbed6448eff",
  "title": "关于党章的提问",
  "created_at": "2026-06-23T11:00:00",
  "updated_at": "2026-06-23T11:00:00"
}
```

---

### 7.2 会话列表

`GET /api/chat/sessions`

**权限**：✅ 已登录（仅返回当前用户的会话）

**成功响应** `200 OK`：
```json
[
  {
    "id": "0243437239764db1b7758dbed6448eff",
    "title": "关于党章的提问",
    "created_at": "2026-06-23T11:00:00",
    "updated_at": "2026-06-23T11:05:00"
  }
]
```

> 按 `updated_at` 倒序排列（最近活跃在前）。

---

### 7.3 删除会话

`DELETE /api/chat/sessions/{session_id}`

**权限**：✅ 已登录（仅能删自己的会话）

**成功响应** `200 OK`：
```json
{
  "detail": "会话已删除"
}
```

> 删除会话会级联删除其下所有消息。

**错误**：`404` 会话不存在

---

### 7.4 历史消息

`GET /api/chat/sessions/{session_id}/messages`

**权限**：✅ 已登录

**成功响应** `200 OK`：
```json
[
  {
    "id": 1,
    "role": "user",
    "content": "什么是三会一课？",
    "meta": { "file_ids": [] },
    "created_at": "2026-06-23T11:01:00"
  },
  {
    "id": 2,
    "role": "assistant",
    "content": "三会一课是指...",
    "meta": {
      "sources": [
        {
          "source": "web",
          "title": "三会一课制度详解",
          "url": "http://www.12371.cn/..."
        }
      ]
    },
    "created_at": "2026-06-23T11:01:05"
  }
]
```

> 按 `id` 升序排列（时间正序）。

---

### 7.5 发送消息（流式）

`POST /api/chat/sessions/{session_id}/messages`

**权限**：✅ 已登录

**请求体**：
```json
{
  "content": "什么是三会一课？",
  "file_ids": ["abc123..."],
  "use_knowledge": true,
  "use_web_search": true
}
```

| 字段 | 类型 | 必填 | 默认 | 说明 |
|---|---|---|---|---|
| content | string | 是 | - | 用户问题 |
| file_ids | string[] | 否 | `[]` | 引用的已上传文件 ID |
| use_knowledge | boolean | 否 | `true` | 启用 IMA + Obsidian 知识检索 |
| use_web_search | boolean | 否 | `false` | 启用 12371.cn/people.com.cn 网页爬取 |

**响应**：`200 OK`，`Content-Type: text/event-stream`（SSE 流式）

> ⚠️ 这是整个系统最核心的接口，返回的是 **SSE 事件流**，不是普通 JSON。
> 详细的事件格式和前端消费方法见 [第10节](#10-sse-流式对话详解)。

---

## 8. 知识库接口

### 8.1 知识源状态

`GET /api/knowledge/sources`

**权限**：✅ 已登录

**成功响应** `200 OK`：
```json
{
  "ima": {
    "configured": true,
    "kb_id": "your-knowledge-base-id"
  },
  "obsidian": {
    "configured": false,
    "vault_path": ""
  },
  "web_search": {
    "domains": ["12371.cn", "people.com.cn"]
  }
}
```

> 前端可用此接口在设置页展示「知识库已连接/未连接」状态。

---

### 8.2 检索知识库

`GET /api/knowledge/search?q=关键词&top_k=5`

**权限**：✅ 已登录

**查询参数**：
| 参数 | 类型 | 必填 | 默认 | 范围 |
|---|---|---|---|---|
| q | string | 是 | - | 检索关键词 |
| top_k | number | 否 | 5 | 1-20 |

> 此接口只检索 IMA + Obsidian，不含网页搜索（网页搜索仅在对话中开启）。

**成功响应** `200 OK`：
```json
{
  "query": "党的建设",
  "chunks": [
    {
      "source": "ima",
      "title": "党章学习笔记",
      "content": "党的建设必须坚决实现四项基本要求...",
      "url": null
    },
    {
      "source": "obsidian",
      "title": "党建笔记 · 三会一课",
      "content": "三会一课是指：支部党员大会、支部委员会、党小组会...",
      "url": "obsidian://三会一课"
    }
  ]
}
```

---

### 8.3 重载 Obsidian 索引

`POST /api/knowledge/obsidian/reload`

**权限**：✅ 已登录

> 当 Obsidian vault 中的笔记有更新时，调用此接口重新加载索引。

**成功响应** `200 OK`：
```json
{
  "detail": "Obsidian vault 已重新加载"
}
```

---

## 9. 文件上传接口

### 9.1 上传文档

`POST /api/upload/file`

**权限**：✅ 已登录

**请求格式**：`multipart/form-data`

| 字段 | 类型 | 说明 |
|---|---|---|
| file | File | 文件二进制 |

**支持的类型**：
| 扩展名 | file_type | 解析方式 |
|---|---|---|
| .pdf | pdf | pypdf 提取文本 |
| .docx | docx | python-docx 提取段落 |
| .doc | doc | 同 docx |
| .txt | txt | 直接读取 |
| .md / .markdown | markdown | 直接读取 |
| .png/.jpg/.jpeg/.gif/.webp | image | 见 9.2 |

**大小限制**：20MB（可配置）

**成功响应** `201 Created`：
```json
{
  "id": "93bfdbeb86524b39b83fc19a97d68d59",
  "original_name": "党建学习资料.txt",
  "file_type": "txt",
  "size": 2048,
  "created_at": "2026-06-23T10:10:58"
}
```

> 上传后，文档会被自动解析为文本。在对话时把返回的 `id` 放入 `file_ids`，AI 即可引用文件内容。

**错误**：
| 状态码 | detail |
|---|---|
| 400 | 不支持的文件类型: .xxx |
| 413 | 文件超过 20MB 限制 |

---

### 9.2 上传图片

`POST /api/upload/image`

**权限**：✅ 已登录

**请求格式**：`multipart/form-data`

**支持类型**：png / jpg / jpeg / gif / webp

**成功响应** `201 Created`：同 9.1

> 图片当前不解析文本（占位）。如需图片内容分析，可后续接入 OCR。

---

### 9.3 我的文件列表

`GET /api/upload/files`

**权限**：✅ 已登录（仅返回当前用户的文件）

**成功响应** `200 OK`：
```json
[
  {
    "id": "93bfdbeb86524b39b83fc19a97d68d59",
    "original_name": "党建学习资料.txt",
    "file_type": "txt",
    "size": 2048,
    "created_at": "2026-06-23T10:10:58"
  }
]
```

> 按 `created_at` 倒序排列。

---

## 10. SSE 流式对话详解

### 10.1 为什么要用 SSE

对话接口 `POST /api/chat/sessions/{id}/messages` 返回的是 **Server-Sent Events 流**，而非普通 JSON。这样 AI 回答可以**逐字流式输出**，用户体验类似 ChatGPT 网页版——边生成边显示，无需等待全部生成完毕。

### 10.2 响应格式

`Content-Type: text/event-stream`

响应体是一系列 SSE 事件，每个事件由 `event:` 行和 `data:` 行组成，事件之间用空行分隔：

```
event: retrieval
data: {"type":"retrieval","chunks":[{"source":"web","title":"...","url":"..."}]}

event: token
data: {"type":"token","content":"三"}

event: token
data: {"type":"token","content":"会一课"}

event: token
data: {"type":"token","content":"是指"}

event: done
data: {"type":"done","message_id":42}
```

### 10.3 事件类型

| event | 触发时机 | data 内容 | 前端处理 |
|---|---|---|---|
| `retrieval` | 知识检索完成后（生成开始前） | `{"type":"retrieval","chunks":[...]}` | 展示引用来源列表 |
| `token` | 每生成一个文本片段 | `{"type":"token","content":"片段"}` | 追加到回答区，实现打字机效果 |
| `done` | 全部生成完毕 | `{"type":"done","message_id":42}` | 标记完成，可启用输入框 |
| `error` | 生成过程出错 | `{"type":"error","message":"..."}` | 显示错误提示 |

### 10.3.1 retrieval 事件详解

```json
{
  "type": "retrieval",
  "chunks": [
    {
      "source": "ima",          // 知识来源
      "title": "党章学习笔记",   // 文档标题
      "url": "http://..."        // 原文链接（可能为 null）
    },
    {
      "source": "web",
      "title": "三会一课制度详解",
      "url": "http://www.12371.cn/..."
    }
  ]
}
```

`source` 取值：`ima`（IMA知识库）｜ `obsidian`（本地笔记）｜ `web`（网页爬取）

### 10.3.2 token 事件详解

```json
{
  "type": "token",
  "content": "三会一课"
}
```

`content` 是一段文本（可能是一个字，也可能是几个字）。前端应**累加拼接**到回答区。

### 10.4 注意事项

1. **不能用 `EventSource`**：浏览器原生 `EventSource` 只支持 GET 请求，而本接口是 POST。需用 `fetch` + `ReadableStream` 手动解析。
2. **必须带 Authorization 头**：所以更不能用 EventSource（它不支持自定义头）。
3. **顺序保证**：事件按顺序到达，`retrieval` 一定在所有 `token` 之前，`done` 一定在最后。
4. **可能没有 retrieval**：如果关闭了知识检索（`use_knowledge: false`）且没有检索到内容，则无 `retrieval` 事件。
5. **可能直接 error**：如未配置 DeepSeek API Key，会直接收到 `error` 事件，无 `token`。

---

## 11. 前端对接完整示例

### 11.1 API 客户端封装（TypeScript）

```typescript
const BASE_URL = 'http://127.0.0.1:8000';

// ===== Token 管理 =====
function getToken(): string | null {
  return localStorage.getItem('access_token');
}
function setToken(token: string) {
  localStorage.setItem('access_token', token);
}
function clearToken() {
  localStorage.removeItem('access_token');
}

// ===== 通用请求函数 =====
async function request<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...options.headers as Record<string, string>,
  };
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const resp = await fetch(`${BASE_URL}${path}`, { ...options, headers });

  // 401 统一处理：清除 token，跳转登录
  if (resp.status === 401) {
    clearToken();
    window.location.href = '/login';
    throw new Error('未登录或登录已过期');
  }

  if (!resp.ok) {
    const err = await resp.json().catch(() => ({ detail: '请求失败' }));
    throw new Error(err.detail || `HTTP ${resp.status}`);
  }

  return resp.json();
}

// ===== 认证 =====
export const auth = {
  login(username: string, password: string) {
    return request<{ access_token: string; role: string; username: string }>(
      '/api/auth/login',
      { method: 'POST', body: JSON.stringify({ username, password }) }
    ).then(data => {
      setToken(data.access_token);
      return data;
    });
  },
  register(username: string, password: string) {
    return request('/api/auth/register', {
      method: 'POST', body: JSON.stringify({ username, password }),
    });
  },
  me() {
    return request<{ id: number; username: string; role: string }>('/api/auth/me');
  },
  logout() {
    clearToken();
  },
};

// ===== 会话管理 =====
export const chat = {
  listSessions() {
    return request<ChatSession[]>('/api/chat/sessions');
  },
  createSession(title?: string) {
    return request<ChatSession>('/api/chat/sessions', {
      method: 'POST', body: JSON.stringify({ title: title || '新对话' }),
    });
  },
  deleteSession(id: string) {
    return request(`/api/chat/sessions/${id}`, { method: 'DELETE' });
  },
  getMessages(sessionId: string) {
    return request<ChatMessage[]>(`/api/chat/sessions/${sessionId}/messages`);
  },
};

// ===== 流式对话（核心）=====
export async function streamChat(
  sessionId: string,
  params: {
    content: string;
    file_ids?: string[];
    use_knowledge?: boolean;
    use_web_search?: boolean;
  },
  callbacks: {
    onRetrieval?: (chunks: SourceInfo[]) => void;
    onToken?: (text: string) => void;
    onDone?: (messageId: number) => void;
    onError?: (message: string) => void;
  }
): Promise<void> {
  const resp = await fetch(
    `${BASE_URL}/api/chat/sessions/${sessionId}/messages`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${getToken()}`,
      },
      body: JSON.stringify({
        content: params.content,
        file_ids: params.file_ids || [],
        use_knowledge: params.use_knowledge ?? true,
        use_web_search: params.use_web_search ?? false,
      }),
    }
  );

  if (!resp.ok) {
    throw new Error(`HTTP ${resp.status}`);
  }

  const reader = resp.body!.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let currentEvent = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop() || ''; // 保留最后不完整的一行

    for (const line of lines) {
      if (line.startsWith('event:')) {
        currentEvent = line.slice(6).trim();
      } else if (line.startsWith('data:')) {
        const dataStr = line.slice(5).trim();
        try {
          const data = JSON.parse(dataStr);
          switch (data.type) {
            case 'retrieval':
              callbacks.onRetrieval?.(data.chunks || []);
              break;
            case 'token':
              callbacks.onToken?.(data.content || '');
              break;
            case 'done':
              callbacks.onDone?.(data.message_id);
              break;
            case 'error':
              callbacks.onError?.(data.message || '未知错误');
              break;
          }
        } catch (e) {
          // JSON 解析失败，忽略
        }
      }
    }
  }
}

// ===== 文件上传 =====
export const upload = {
  async uploadFile(file: File) {
    const formData = new FormData();
    formData.append('file', file);
    const resp = await fetch(`${BASE_URL}/api/upload/file`, {
      method: 'POST',
      headers: { 'Authorization': `Bearer ${getToken()}` },
      // 注意：上传文件时不要设 Content-Type，浏览器会自动设置 multipart boundary
      body: formData,
    });
    if (!resp.ok) throw new Error('上传失败');
    return resp.json();
  },
  listFiles() {
    return request<UploadedFile[]>('/api/upload/files');
  },
};
```

### 11.2 React 流式对话组件示例

```tsx
import { useState, useRef } from 'react';
import { streamChat } from './api';

function ChatWindow({ sessionId }: { sessionId: string }) {
  const [answer, setAnswer] = useState('');
  const [sources, setSources] = useState<SourceInfo[]>([]);
  const [loading, setLoading] = useState(false);
  const answerRef = useRef('');

  async function handleSend(question: string) {
    setLoading(true);
    setAnswer('');
    setSources([]);
    answerRef.current = '';

    await streamChat(
      sessionId,
      {
        content: question,
        use_knowledge: true,
        use_web_search: true,
      },
      {
        onRetrieval: (chunks) => {
          setSources(chunks);
        },
        onToken: (text) => {
          answerRef.current += text;
          setAnswer(answerRef.current);  // 触发重渲染
        },
        onDone: () => {
          setLoading(false);
        },
        onError: (msg) => {
          setAnswer(`[错误] ${msg}`);
          setLoading(false);
        },
      }
    );
  }

  return (
    <div>
      {/* 引用来源 */}
      {sources.length > 0 && (
        <div className="sources">
          <h4>参考来源</h4>
          {sources.map((s, i) => (
            <div key={i}>
              <span className="badge">{s.source}</span>
              {s.url ? <a href={s.url}>{s.title}</a> : s.title}
            </div>
          ))}
        </div>
      )}

      {/* 回答区（流式输出）*/}
      <div className="answer">{answer}</div>

      {/* 输入框 */}
      <input
        type="text"
        disabled={loading}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && !loading) {
            handleSend((e.target as HTMLInputElement).value);
            (e.target as HTMLInputElement).value = '';
          }
        }}
      />
    </div>
  );
}
```

### 11.3 Vue 3 流式对话示例

```vue
<template>
  <div>
    <!-- 引用来源 -->
    <div v-if="sources.length" class="sources">
      <h4>参考来源</h4>
      <div v-for="(s, i) in sources" :key="i">
        <span class="badge">{{ s.source }}</span>
        <a v-if="s.url" :href="s.url">{{ s.title }}</a>
        <span v-else>{{ s.title }}</span>
      </div>
    </div>

    <!-- 回答区 -->
    <div class="answer">{{ answer }}</div>

    <!-- 输入框 -->
    <input
      v-model="question"
      :disabled="loading"
      @keyup.enter="handleSend"
      placeholder="输入问题..."
    />
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { streamChat } from './api';

const props = defineProps<{ sessionId: string }>();

const question = ref('');
const answer = ref('');
const sources = ref<SourceInfo[]>([]);
const loading = ref(false);

async function handleSend() {
  if (!question.value.trim() || loading.value) return;
  const q = question.value;
  question.value = '';
  loading.value = true;
  answer.value = '';
  sources.value = [];

  await streamChat(
    props.sessionId,
    { content: q, use_knowledge: true, use_web_search: true },
    {
      onRetrieval: (chunks) => { sources.value = chunks; },
      onToken: (text) => { answer.value += text; },
      onDone: () => { loading.value = false; },
      onError: (msg) => {
        answer.value = `[错误] ${msg}`;
        loading.value = false;
      },
    }
  );
}
</script>
```

### 11.4 典型业务流程

```
用户打开应用
  └─> 调用 GET /api/auth/me 验证 token
       ├─ 401 → 跳转登录页
       └─ 200 → 展示主界面

登录页
  └─> POST /api/auth/login
       └─> 存 access_token 到 localStorage

主界面
  ├─> GET /api/chat/sessions → 渲染会话列表（左侧栏）
  ├─> 点击会话 → GET /api/chat/sessions/{id}/messages → 渲染历史消息
  └─> 新建会话 → POST /api/chat/sessions

发送消息
  ├─> 用户输入 → 调用 streamChat()（第11.2节）
  │     ├─ onRetrieval → 显示「参考来源」卡片
  │     ├─ onToken → 追加到回答区（打字机效果）
  │     ├─ onDone → 标记完成
  │     └─ onError → 显示错误
  └─> 完成后可继续发送（自动带上历史上下文）

上传文件
  ├─> POST /api/upload/file → 拿到 file_id
  └─> 发消息时在 file_ids 中带上 file_id → AI 引用文件内容
```

---

## 12. 错误码参考

| HTTP 状态码 | 含义 | 前端处理 |
|---|---|---|
| 200 | 成功 | - |
| 201 | 创建成功 | - |
| 400 | 请求参数错误 / 业务冲突 | 显示 `detail` |
| 401 | 未认证 / token 过期 | 清除 token，跳转登录 |
| 403 | 无权限 | 显示 `detail` |
| 404 | 资源不存在 | 显示 `detail` |
| 413 | 文件过大 | 提示用户压缩 |
| 422 | 字段校验失败 | 显示校验错误 |
| 500 | 服务器内部错误 | 提示「服务异常，请稍后重试」 |

### 常见错误 detail

| 场景 | 状态码 | detail |
|---|---|---|
| 用户名已存在 | 400 | 用户名已存在 |
| 密码错误 | 401 | 用户名或密码错误 |
| 账号被禁用 | 403 | 账号已被禁用 |
| token 过期 | 401 | 未认证或凭证已失效 |
| 非管理员访问管理接口 | 403 | 需要管理员权限 |
| 改/删他人信息 | 403 | 无权修改他人信息 |
| 会话不存在 | 404 | 会话不存在 |
| 文件类型不支持 | 400 | 不支持的文件类型: .xxx |
| DeepSeek 未配置 | SSE error 事件 | 未配置 DEEPSEEK_API_KEY |

---

## 附：开发调试

### Swagger UI

启动后端后访问 `http://127.0.0.1:8000/docs`：
1. 调用 `POST /api/auth/login` 获取 token
2. 点击页面顶部 **Authorize** 按钮
3. 输入 `Bearer <token>`
4. 即可在文档内直接调用所有需鉴权接口

### CORS 配置

前端开发服务器地址需加入后端 `.env` 的 `CORS_ORIGINS`：

```ini
CORS_ORIGINS=http://localhost:5173,http://localhost:3000,http://your-frontend.com
```

> Vite 默认 5173，Next.js 默认 3000，多个用逗号分隔。

### SSE 注意事项

如果前端通过 Nginx 反向代理访问后端，需确保 Nginx 关闭缓冲：

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:8000;
    proxy_buffering off;          # 关键：SSE 必须关闭
    proxy_cache off;
    proxy_read_timeout 300s;      # 流式响应超时调大
}
```
