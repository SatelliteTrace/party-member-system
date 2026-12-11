# Agent 架构说明

## 为什么旧版本还不是完整 Agent

旧版 `rag.stream_answer()` 的执行路径在调用前已经固定：保存消息、检索、拼接上下文、调用模型、保存回答。模型只能生成文本，不能根据任务动态决定下一步。

新版把模型放进一个有界控制循环：

```text
用户目标
  ↓
加载会话与权限上下文
  ↓
模型选择：直接回答 / 调用工具
  ↓                    ↑
校验工具名与权限 → 执行 → 返回结构化观察结果
  ↓
形成最终答复 / 达到最大步数后停止
```

## 核心分层

| 层 | 文件 | 职责 |
|---|---|---|
| Contracts | `app/agent/contracts.py` | Run、Context、Tool 契约 |
| Registry | `app/agent/registry.py` | 工具发现与白名单 |
| Model adapter | `app/agent/llm.py` | OpenAI-compatible tool calling |
| Tools | `app/agent/tools.py` | 党建知识与业务能力 |
| Runtime | `app/agent/runtime.py` | 有界循环、执行轨迹、停止条件 |
| Transport | `app/routers/agent.py` | 鉴权、会话隔离、SSE |

## 安全模型

- 模型只能调用 Registry 中存在的工具；
- 工具由后端重新检查用户身份与数据归属；
- 当前只开放 `risk=read` 的工具；
- 未知工具和写操作默认拒绝；
- 最大步数为 10，避免无限循环；
- 工具输出会截断，避免上下文无限增长；
- 最终消息保存工具轨迹，便于审计。

## 下一阶段的写操作

写操作不应直接照搬只读工具。建议引入两阶段协议：

1. Agent 调用 `prepare_*` 工具生成操作计划和确认摘要；
2. 前端展示影响对象与数据变化；
3. 用户显式确认并获得短期 confirmation token；
4. Agent 调用 `commit_*` 工具，后端再次校验身份、角色、token 与幂等键；
5. 写入审计日志并返回结果。

适合逐步加入的能力：提交思想汇报、创建待办草稿、补全档案草稿。审批、驳回、发展阶段推进应长期保留人工确认。

## 大型 Obsidian 知识库

当前版本使用 SQLite FTS5 持久化索引替代逐请求遍历全部 Markdown：

- 默认只索引 `wiki`，避免与 `plain_text`、`raw` 重复；
- 按 Markdown 标题和长度切分知识块；
- 使用路径、修改时间、大小与内容摘要判断变化；
- 支持新增、修改和删除的增量同步；
- 标题、章节标题和正文使用不同检索权重；
- 构建在后台线程运行，可以查询进度或取消；
- 聊天检索通过线程池运行，不阻塞异步事件循环。

管理接口：

```text
POST /api/knowledge/obsidian/index-build
GET  /api/knowledge/obsidian/index-status
POST /api/knowledge/obsidian/index-cancel
```

单机部署可以使用进程内任务。多 worker 或多实例部署时，应迁移到 Celery/RQ，并确保只有一个索引写入者。

## 与 OpenCode 思路的对应关系

| OpenCode 思路 | 本项目实现 |
|---|---|
| Session-driven | 复用 `ChatSession` |
| Custom tools | `AgentTool` + `ToolRegistry` |
| Permission | 工具风险等级 + 后端身份校验 |
| Event stream | SSE step/tool/token 事件 |
| Provider-independent boundary | OpenAI-compatible model adapter |
| Bounded execution | `max_steps` 停止条件 |

这里借鉴的是 Agent Harness 结构，不是把 OpenCode 当作 Python 库嵌进 Web 后端。OpenCode 本身是面向软件工程和文件/终端工具的客户端—服务器系统；党建业务需要更严格的领域工具和权限边界。
