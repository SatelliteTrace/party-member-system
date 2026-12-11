# 知识库问答机器人后端

基于 **FastAPI + DeepSeek + IMA 知识库 + Obsidian 本地库 + 网页爬取** 的 RAG 问答机器人后端，支持多轮对话记忆、用户管理、文件/图片上传。

## 功能特性

- **多轮对话**：会话级上下文记忆，SSE 流式输出（类网页版大模型体验）
- **三路知识检索**：
  - IMA 知识库（通过 IMA OpenAPI 检索）
  - Obsidian 本地 vault（读取 markdown，关键词检索）
  - 网页爬取（限定 `12371.cn` / `people.com.cn` 白名单域名）
- **DeepSeek 大模型**：OpenAI 兼容协议，流式生成
- **用户管理**：注册/登录/JWT 鉴权、用户 CRUD、管理员/普通用户角色
- **文件上传**：PDF / Word / TXT / Markdown 解析入库，图片上传
- **安全**：bcrypt 密码哈希、JWT token、CORS、会话隔离

## 技术栈

| 层 | 技术 |
|---|---|
| Web 框架 | FastAPI 0.115 + Uvicorn |
| 数据库 | SQLite（aiosqlite 异步驱动），可平滑迁移 PostgreSQL |
| ORM | SQLAlchemy 2.0（异步） |
| 鉴权 | python-jose (JWT) + passlib/bcrypt |
| 大模型 | DeepSeek（httpx 调用 OpenAI 兼容接口） |
| 网页解析 | BeautifulSoup4 + lxml |
| 文档解析 | pypdf / python-docx / Pillow |
| 流式输出 | sse-starlette |

## 目录结构

```
backend/
├── app/
│   ├── main.py              # FastAPI 入口、CORS、路由挂载
│   ├── config.py            # 配置（环境变量读取）
│   ├── database.py          # 异步引擎、会话工厂、建表
│   ├── models.py            # ORM 模型：User/ChatSession/ChatMessage/UploadedFile
│   ├── schemas.py           # Pydantic 请求/响应模型
│   ├── security.py          # 密码哈希 + JWT
│   ├── deps.py              # 鉴权依赖（当前用户/管理员）
│   ├── routers/
│   │   ├── auth.py          # 注册/登录/me
│   │   ├── users.py         # 用户 CRUD
│   │   ├── chat.py          # 会话管理 + SSE 流式消息
│   │   ├── knowledge.py     # 知识库检索/状态
│   │   └── upload.py        # 文件/图片上传
│   └── services/
│       ├── base.py          # 共享数据结构 KnowledgeChunk
│       ├── deepseek.py      # DeepSeek 流式/非流式客户端
│       ├── ima_kb.py        # IMA OpenAPI 检索
│       ├── obsidian_kb.py   # Obsidian vault 读取检索
│       ├── web_search.py    # 白名单域名网页爬取
│       ├── file_parser.py   # PDF/Word/TXT/图片解析
│       └── rag.py           # RAG 编排（检索→拼接→流式生成）
├── data/                    # SQLite 数据库文件
├── uploads/                 # 上传文件存储
├── tests/                   # 测试脚本
├── requirements.txt
├── pytest.ini
├── .env.example
└── run.py                   # 开发启动脚本
```

## 快速开始

### 1. 安装依赖

```bash
cd backend
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. 配置环境变量

```bash
cp .env.example .env
```

编辑 `.env`，**至少配置以下项**：

```ini
# 必填：DeepSeek API Key（https://platform.deepseek.com 获取）
DEEPSEEK_API_KEY=sk-your-key

# IMA 知识库（https://ima.qq.com/agent-interface 获取 Client ID / API Key）
IMA_CLIENT_ID=your-client-id
IMA_API_KEY=your-api-key
IMA_KB_ID=your-knowledge-base-id

# Obsidian 本地 vault 路径（指向含 .md 的根目录）
OBSIDIAN_VAULT_PATH=C:/Users/yourname/MyVault

# 生产环境务必修改
SECRET_KEY=替换为随机长字符串
ADMIN_PASSWORD=修改默认管理员密码
```

> 未配置的知识源会自动跳过，不影响服务启动。

### 3. 启动服务

```bash
python run.py
# 或
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

启动后：
- API 文档（Swagger）：http://localhost:8000/docs
- 健康检查：http://localhost:8000/health
- 默认管理员账号：`admin` / `admin123456`（首次启动自动创建，请尽快改密码）

> **端口配置**：`run.py` 默认绑定 `127.0.0.1:8000`，可通过环境变量覆盖：
> ```bash
> PORT=8001 python run.py          # 换端口
> HOST=0.0.0.0 python run.py       # 监听公网网卡（需管理员权限，且注意防火墙）
> ```
> 若默认端口被占用，`run.py` 会自动尝试 8001/8080/8888/9000/9777/7777。
>
> **Windows 启动报 `WinError 10013/10048`？**
> 通常是 `0.0.0.0:8000` 被占用或权限不足。用默认的 `127.0.0.1` 绑定即可（公网访问走反向代理/ngrok/cloudflared 转发到 localhost）。若仍报错，用 `PORT=9000 python run.py` 换端口。

## 测试

### 自动化测试（pytest）

```bash
cd backend
pip install pytest pytest-asyncio httpx
pytest tests/test_api.py -v
```

### 手动测试（curl）

另起一个终端启动后端后：

```bash
bash tests/manual_test.sh
```

该脚本依次测试：健康检查 → 登录 → 注册 → 创建会话 → 知识检索 → 流式对话 → 文件上传 → 历史消息 → 用户管理。

### 在 Swagger UI 中测试

1. 打开 http://localhost:8000/docs
2. 调用 `POST /api/auth/login` 获取 token
3. 点击右上角「Authorize」，输入 `Bearer <token>`
4. 即可在文档内直接调用所有需鉴权接口

## API 接口一览

### 认证
| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/auth/register` | 注册（用户名+密码） |
| POST | `/api/auth/login` | 登录，返回 JWT |
| GET | `/api/auth/me` | 当前用户信息 |

### 用户管理（部分需管理员）
| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/users` | 用户列表（管理员） |
| POST | `/api/users` | 创建用户（管理员） |
| PUT | `/api/users/{id}` | 修改用户（自己或管理员） |
| DELETE | `/api/users/{id}` | 删除用户（自己或管理员） |

### 对话
| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/chat/sessions` | 创建会话 |
| GET | `/api/chat/sessions` | 会话列表 |
| DELETE | `/api/chat/sessions/{id}` | 删除会话 |
| GET | `/api/chat/sessions/{id}/messages` | 历史消息 |
| POST | `/api/chat/sessions/{id}/messages` | **发送消息（SSE 流式）** |

**流式消息请求体：**
```json
{
  "content": "你的问题",
  "file_ids": ["上传文件返回的id"],
  "use_knowledge": true,
  "use_web_search": false
}
```

**SSE 事件流：**
```
event: retrieval   data: {"chunks":[{"source":"obsidian","title":"...","url":"..."}]}
event: token       data: {"content":"回答"}
event: token       data: {"content":"的"}
event: token       data: {"content":"片段"}
event: done        data: {"message_id":42}
```

### 知识库
| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/knowledge/sources` | 各知识源配置状态 |
| GET | `/api/knowledge/search?q=关键词` | 检索 IMA+Obsidian |
| POST | `/api/knowledge/obsidian/reload` | 重新加载 Obsidian 索引 |

### 文件上传
| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/upload/file` | 上传文档（PDF/Word/TXT/MD） |
| POST | `/api/upload/image` | 上传图片 |
| GET | `/api/upload/files` | 我的文件列表 |

## 公网访问部署

### 方案 A：内网穿透（最快，适合测试/小规模）

**使用 ngrok：**
```bash
# 安装 ngrok 后
ngrok http 8000
# 获得公网地址如 https://xxxx.ngrok-free.app
```

**使用 Cloudflare Tunnel（免费、稳定，推荐）：**
```bash
# 安装 cloudflared 后
cloudflared tunnel --url http://localhost:8000
```

然后把公网地址加入 `.env` 的 `CORS_ORIGINS`：
```ini
CORS_ORIGINS=https://xxxx.ngrok-free.app,https://your-frontend.com
```

### 方案 B：云服务器部署（生产推荐）

```bash
# 1. 服务器上克隆代码、安装依赖、配置 .env
# 2. 用 gunicorn + uvicorn worker 运行
pip install gunicorn
gunicorn app.main:app -w 4 -k uvicorn.workers.UvicornWorker -b 0.0.0.0:8000

# 3. 用 Nginx 反向代理 + HTTPS
# nginx.conf 示例
# location /api/ {
#     proxy_pass http://127.0.0.1:8000;
#     proxy_set_header Host $host;
#     proxy_buffering off;          # SSE 必须关闭缓冲
#     proxy_read_timeout 300s;
# }
```

> **SSE 流式接口关键**：Nginx 必须设置 `proxy_buffering off;`，否则流式响应会被缓冲，前端无法实时收到 token。

## 前端对接说明

前端聊天界面需实现：

1. **登录态**：登录后把 `access_token` 存 localStorage，所有请求带 `Authorization: Bearer <token>`
2. **流式对话**：用 `EventSource` 或 `fetch` + ReadableStream 消费 SSE
   - `fetch` 方式更灵活（可带 header），推荐：
   ```js
   const resp = await fetch(`/api/chat/sessions/${sid}/messages`, {
     method: "POST",
     headers: { "Content-Type": "application/json", "Authorization": `Bearer ${token}` },
     body: JSON.stringify({ content, use_knowledge: true })
   });
   const reader = resp.body.getReader();
   const decoder = new TextDecoder();
   // 解析 SSE: 按 "event: xxx\ndata: {...}\n\n" 分帧
   ```
3. **多轮记忆**：后端自动维护，前端只需传 `session_id`
4. **文件上传**：先调 `/api/upload/file` 拿到 `file_id`，再在发消息时放进 `file_ids`

## 配置项说明

| 环境变量 | 说明 | 默认值 |
|---|---|---|
| `SECRET_KEY` | JWT 签名密钥 | 需修改 |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD` | 初始管理员 | admin / admin123456 |
| `DEEPSEEK_API_KEY` | DeepSeek API Key | 必填 |
| `DEEPSEEK_MODEL` | 模型名 | deepseek-chat |
| `IMA_CLIENT_ID` / `IMA_API_KEY` / `IMA_KB_ID` | IMA 凭证 | 选填 |
| `OBSIDIAN_VAULT_PATH` | Obsidian vault 路径 | 选填 |
| `WEB_SEARCH_DOMAINS` | 网页搜索白名单域名 | 12371.cn,people.com.cn |
| `CORS_ORIGINS` | 允许的前端来源 | localhost:5173,localhost:3000 |
| `MAX_UPLOAD_SIZE_MB` | 上传大小限制 | 20 |

## 安全建议（生产环境）

1. 修改 `SECRET_KEY` 为随机长字符串（`python -c "import secrets;print(secrets.token_hex(32))"`）
2. 修改默认管理员密码
3. 数据库迁移到 PostgreSQL（改 `sqlite_url` 为 `postgresql+asyncpg://...`）
4. 启用 HTTPS
5. 接入速率限制（如 `slowapi`）
6. 图片 OCR：接入 paddleocr 或腾讯云 OCR 以支持图片内容分析
