# 前端对接 Python 后端 · 运行指南

## 前置条件

1. **Python 后端正在运行**（已启动在 http://127.0.0.1:8000）
2. Node.js 已安装

## 已完成的配置改动

### 1. `vite.config.ts`（已加代理）
新增 `/api` 代理到 `http://127.0.0.1:8000`，可用 `BACKEND_URL` 环境变量覆盖后端地址。

### 2. `package.json`（已加脚本）
新增 `dev:backend` 脚本，直接用 Vite 启动（绕开 `server.ts` 的 Gemini mock）。

## 运行步骤

打开终端，进入前端目录：

```bash
cd "G:\下载\中财会计学院智能qa"
```

### 第 1 步：安装依赖（首次）

```bash
npm install
```

### 第 2 步：启动前端（连 Python 后端）

```bash
npm run dev:backend
```

> ⚠️ 不要用 `npm run dev`，那个跑的是 `server.ts`（Gemini mock 后端）。
> 要连 Python 后端必须用 `npm run dev:backend`。

### 第 3 步：打开浏览器

访问 **http://localhost:5173**

- 用 `admin` / `admin123456` 登录
- 或注册新账号

## 验证清单

启动后应能看到：

| 检查项 | 预期 |
|---|---|
| 登录页 | 显示「会计学院智能问答系统·登录中心」 |
| 登录成功 | 左侧栏显示历史会话 + 知识库连接状态（IMA: LIVE） |
| 发送消息 | AI 流式打字机输出，回答带【来源】标注 |
| 新建会话 | 左侧栏顶部出现新会话 |
| 上传文件 | 输入框左侧回形针按钮可上传 PDF/Word/TXT |
| 多轮对话 | 第二轮能记住第一轮内容 |

## 端口说明

| 服务 | 地址 | 说明 |
|---|---|---|
| Python 后端 | http://127.0.0.1:8000 | FastAPI + DeepSeek + IMA |
| 前端 Vite | http://localhost:5173 | React 开发服务器 |
| 后端 API 文档 | http://127.0.0.1:8000/docs | Swagger UI |

前端通过 Vite 代理把 `/api/*` 转发到后端 8000 端口，浏览器看到的是同源请求，无跨域问题。

## 常见问题

### Q: 启动后页面空白 / 报错 connect ECONNREFUSED
后端没启动。先在另一个终端运行：
```bash
cd "C:\Users\Povman\WorkBuddy\2026-06-23-17-50-48\backend"
D:\Anaconda\python.exe run.py
```

### Q: 登录提示「用户名或密码错误」
用默认管理员：`admin` / `admin123456`。或注册新账号。

### Q: 发消息后一直转圈不回答
检查后端终端日志。最可能是 DeepSeek API Key 未配置或网络问题。
访问 http://127.0.0.1:8000/health 看 `deepseek` 是否为 true。

### Q: 想换后端地址
```bash
set BACKEND_URL=http://127.0.0.1:9000
npm run dev:backend
```

### Q: 端口 5173 被占用
```bash
npx vite --port 5174 --host 127.0.0.1
```
（5174 也需加入后端 `.env` 的 `CORS_ORIGINS`）

## 如果还是想用 Gemini mock 后端

```bash
npm run dev
```
这会跑 `server.ts`（需要配置 `GEMINI_API_KEY`），与本 Python 后端无关。
