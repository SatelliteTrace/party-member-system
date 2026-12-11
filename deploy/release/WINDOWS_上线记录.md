# Windows Server 正式上线记录

日期：2026-10-21。服务器：8.130.91.245，Windows Server 2022。

## 当前入口与服务

- 用户网站：http://8.130.91.245/
- 管理端：http://8.130.91.245/admin/
- 正式后端：127.0.0.1:8888，外部请求通过 Nginx 80 端口转发。
- PartyBackend 与 PartyNginx 均为 Running、Auto，由 Windows 服务管理，无需保持 PowerShell 窗口打开。
- 新版目录：`C:\opt\party-building-20261021`。
- 后端目录：`C:\opt\party-building-20261021\backend\backend`。
- 旧目录保留：`C:\Users\Administrator\Desktop\System`。新版本 uploads 使用目录联接指向原上传目录，勿删除旧目录。
- 数据库沿用原 MySQL，原账号和历史数据保留；新增首次登录改密标记字段。

## 验证记录

1. 公网 `/`、`/admin/` 的 HTML 与本地新版构建逐字节一致，JS/CSS 返回 200。
2. 正式 Nginx 入口登录返回 200，后端健康检查返回 ok，DeepSeek 启用密钥数量为 7。
3. IMA 新凭证认证成功，已按用户选择配置“党建知识库”；知识库列表共 12 项且名称正确，检索“发展党员”返回 23 项。
4. 新增 Obsidian 资料已入库和索引；正式接口查询“数智力量”命中 2 个新增资料分块。
5. 切换前已对同版本测试服务执行真实文字文件及 PDF 审核，均 success=true，PDF 返回识别文字稿。问答开启知识库及联网搜索后，正常返回 retrieval/token/done 事件，无 error 事件。
6. 7 项知识库连接与检索回归测试通过。临时问答验收会话已删除，审核测试上传文件由接口自动清理。

上述是功能验收，不是 50–100 人并发压力测试，也不是完整安全审计。

## 运维

管理员 PowerShell 查看服务：

```powershell
Get-Service PartyBackend,PartyNginx
```

修改后端代码或 `.env` 后重启正式后端：

```powershell
Restart-Service PartyBackend
Invoke-RestMethod http://127.0.0.1:8888/health
```

本机测试 8889 服务不参与正式网站。可以在之前启动该服务的 PowerShell 窗口按 Ctrl+C 关闭，不影响正式服务。

## 备份与回滚

- 初始备份：`C:\opt\party-backup-20261021`，含数据库、上传资料、原 Nginx 配置与服务注册表导出。
- 切换前新备份：`C:\opt\party-backup-20261021\before-cutover`，含最新数据库和新版环境配置。
- 本轮修复原文件：`C:\opt\party-backup-20261021\knowledge-fix`。

如需回滚应用，管理员 PowerShell 执行：

```powershell
powershell -NoProfile -File C:\opt\party-building-20261021\windows_switch.ps1 -Rollback
```

该命令恢复旧后端和旧前端目录，不恢复数据库、不删除新产生的数据。数据库回滚应单独评估新增数据，不能直接覆盖。

Nginx 以 LocalSystem 身份运行，SSH 会话热重载事件访问受限。脚本先运行 `nginx -t`，再通过 `Restart-Service PartyNginx` 加载配置；不修改系统 ACL，也不影响其他应用服务。

## 后续必须关注

- 当前公网使用 HTTP，建议配置域名和 HTTPS 后再处理真实敏感材料。
- 现有密码实现仍为明文比较/存储；这是已有设计，尚未在此次部署中迁移。正式扩大使用前应改成安全密码哈希，并处理既有账号迁移。
- 服务器登录密码与 API 凭证曾在聊天中明文提供，建议轮换；凭证不写入此说明或发布包。
- 本次知识库更新仅覆盖选定栏目新增文章，并非全站完整同步。尚未创建定时更新任务。
