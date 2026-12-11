> 上传说明（2026-12-11）：本仓库来自本地 `System-agent-next` 开发目录，包含用户端、管理端、后端和部署文档。未包含 API 密钥、实际环境配置、数据库、用户上传材料、Obsidian 私有知识库及依赖目录。运行前请自行配置后端 `.env`、安装依赖并设置知识库路径。OCR 支持按 `DOCUMENT_OCR_PROVIDER` 选择 `paddleocr` 或原有 `deepseek` 路径；本地会话的临时启动配置不随源码上传。历史上线记录描述历史状态，不代表当前线上服务已更新。

# 会扬·红帆党建 Agent Next

这是从原系统隔离出来的 Agent 化改进版本，原目录 `System/` 未被修改。

## 部署入口

- 常规上云步骤：[`DEPLOYMENT.md`](./DEPLOYMENT.md)
- 50—100篇批量上传、多人并发、容量边界和压测：[`PRODUCTION_CAPACITY.md`](./PRODUCTION_CAPACITY.md)
- Linux生产配置样例：[`deploy/nginx.conf`](./deploy/nginx.conf)、[`deploy/party-building.service`](./deploy/party-building.service)
- 阿里云Windows Server清单：[`部署操作步骤清单.md`](./部署操作步骤清单.md)

## 本版本改变了什么

旧链路是固定的“检索 → 拼上下文 → 调模型”。新链路增加了一个有界 Agent Runtime：

1. 模型先判断用户目标；
2. 自主选择白名单工具；
3. 读取工具结果后继续判断；
4. 最多执行指定步数；
5. 最终回答与工具轨迹一并持久化；
6. SSE 实时发送步骤和工具事件。
7. 多条DeepSeek密钥按最少占用与轮询分配，并在限流、超时或上游故障时自动切换；问答与审核使用独立并发通道。

设计借鉴 OpenCode 的 session、tool registry、permission 和 event-stream 思路，但不会向党建 Agent 开放 Shell 或任意文件系统权限。

## 当前只读工具

- `search_party_knowledge`：检索 IMA、Obsidian，可选白名单网页；
- `get_my_party_profile`：读取当前用户党员档案；
- `list_my_tasks`：查询当前用户待办；
- `get_workflow_status`：查询有权限查看的流程实例；
- `read_uploaded_files`：读取本次附带的用户文件。
- `generate_party_quiz`：识别自然语言出题意图并生成可交互测验。

所有工具均由后端注册；模型不能调用未注册工具。首版不允许 Agent 自动审批、驳回或推进工作流。

## API

先使用原接口创建会话：

```http
POST /api/chat/sessions
```

再启动 Agent run：

```http
POST /api/agent/sessions/{session_id}/runs
Authorization: Bearer <token>
Content-Type: application/json

{
  "message": "结合我的档案，告诉我现在有哪些待办，并检索相关制度依据",
  "model": "deepseek-chat",
  "max_steps": 6,
  "file_ids": []
}
```

事件包括：`agent_step`、`tool_start`、`tool_result`、`token`、`done`、`error`。

查看 Agent 可用工具：

```http
GET /api/agent/tools
```

## 后续路线

1. 前端增加 Agent 执行轨迹面板；
2. 将思想汇报审核包装为长任务工具；
3. 增加需人工确认的写操作工具；
4. 将工具协议独立为 MCP Server；
5. 增加 run/step/tool-call 数据表、取消、重试与审计；
6. 为每类党建任务建立专用 Agent 配置和评测集。

## Obsidian 大型知识库

新版默认把 Vault 的 `wiki` 目录增量构建到 `./data/obsidian_fts.db`，不再为每次查询扫描全部 Markdown。配置真实路径后调用：

```http
POST /api/knowledge/obsidian/index-build
GET  /api/knowledge/obsidian/index-status
```

构建在后台执行；`OBSIDIAN_INCLUDE_DIRS` 可用逗号配置多个知识目录。
