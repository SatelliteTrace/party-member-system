# 党建智能问答系统 — 上云部署指南

> 目标：让公网用户通过域名/公网IP访问问答系统和管理后台
>
> 50—100篇批量上传、多人访问的容量边界和压测办法见 [PRODUCTION_CAPACITY.md](./PRODUCTION_CAPACITY.md)。生产环境请优先采用 `deploy/` 中的Nginx与systemd配置。

---

## 一、系统架构概览

```
公网用户
    │
    ▼
┌─────────────────────────────────┐
│  Nginx (反向代理 + HTTPS)        │  ← 443/80 端口
│  - / → 前端问答系统 (静态文件)     │
│  - /admin → 台账系统 (静态文件)    │
│  - /api → 后端 FastAPI (8888)    │
│  - /uploads → 静态文件服务         │
└─────────────────────────────────┘
    │
    ├── 前端1：问答系统 (npm run build → dist/)
    ├── 前端2：台账系统 (npm run build → dist/)
    ├── 后端：FastAPI + Uvicorn (8888端口)
    ├── 数据库：MySQL 8.0
    ├── 知识库：Obsidian vault (本地文件)
    └── 外部API：DeepSeek + IMA知识库
```

---

## 二、服务器选型建议

### 推荐方案：4核8GB云服务器

| 配置项 | 推荐值 | 说明 |
|--------|--------|------|
| CPU/内存 | 4核8GB | 正式试运行推荐；2核4GB仅适合小规模验证 |
| 系统盘 | 80GB SSD | 系统、代码、日志、数据库与知识库 |
| 带宽 | 5—10Mbps | 文本为主，批量上传时建议10Mbps |
| 系统 | Ubuntu 22.04 LTS | 稳定，软件源丰富 |
| 价格 | 以采购时云厂商报价为准 | 活动价格和地域差异较大 |

> 备选：阿里云ECS、华为云耀云服务器，配置类似。

---

## 三、域名与备案

### 3.1 域名注册
- 在腾讯云/阿里云注册域名（如 `cufeparty.cn`）
- 学生优惠：.cn 域名首年约 10 元

### 3.2 ICP备案（必须）
- **中国大陆服务器必须备案**，否则无法通过80/443端口访问
- 腾讯云控制台 → 网站备案 → 提交材料（身份证+学生证）
- 备案周期：7-20个工作日
- **临时方案**：备案期间可用 IP:端口 直接访问（如 `http://123.45.67.89:5173`）

### 3.3 DNS解析
备案通过后，在域名控制台添加 A 记录：
```
A  cufeparty.cn        →  服务器公网IP
A  admin.cufeparty.cn  →  服务器公网IP  (可选，台账系统子域名)
```

---

## 四、部署步骤（详细）

### 步骤1：服务器初始化

```bash
# SSH 登录服务器
ssh root@你的服务器IP

# 更新系统
apt update && apt upgrade -y

# 安装基础软件
apt install -y python3.11 python3.11-venv nodejs npm mysql-server nginx git

# 安装 Node.js 18+（如果 apt 的版本太旧）
curl -fsSL https://deb.nodesource.com/setup_18.x | bash -
apt install -y nodejs

# 后端使用 systemd 守护；无需用 PM2 托管 Python
```

### 步骤2：配置 MySQL

```bash
# 启动 MySQL
systemctl start mysql
systemctl enable mysql

# 安全初始化
mysql_secure_installation

# 创建数据库和用户
mysql -u root -p
```

```sql
CREATE DATABASE party_building_qa CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'partyapp'@'localhost' IDENTIFIED BY '你的强密码';
GRANT ALL PRIVILEGES ON party_building_qa.* TO 'partyapp'@'localhost';
FLUSH PRIVILEGES;
```

### 步骤3：上传项目代码

```bash
# 在服务器上创建项目目录
mkdir -p /opt/party-building
cd /opt/party-building

# 方式1：从本地通过 git 推送（推荐）
git clone 你的git仓库地址 .

# 方式2：通过 scp 上传（如果没用 git）
# 在本地执行：
# scp -r G:/桌面/党建问答项目/backend root@服务器IP:/opt/party-building/
# scp -r G:/桌面/党建问答项目/frontend root@服务器IP:/opt/party-building/
```

### 步骤4：配置后端

```bash
cd /opt/party-building/backend/backend

# 创建 Python 虚拟环境
python3.11 -m venv venv
source venv/bin/activate

# 安装依赖
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env
nano .env
```

**修改 `.env` 关键配置：**
```ini
# 数据库（使用服务器上的 MySQL）
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=partyapp
MYSQL_PASSWORD=你的强密码
MYSQL_DATABASE=party_building_qa

# DeepSeek API Key（保持原有）
DEEPSEEK_API_KEY=sk-xxxxxx

# Obsidian 知识库路径（服务器上的路径）
OBSIDIAN_VAULT_PATH=/opt/party-building/obsidian知识库

# CORS（加上你的域名）
CORS_ORIGINS=https://cufeparty.cn,https://admin.cufeparty.cn

# 密钥（改为随机字符串）
SECRET_KEY=用-python3 -c "import secrets; print(secrets.token_hex(32))" 生成
```

```bash
# 初始化数据库表
python run.py  # 首次运行会自动建表

# 使用仓库中的生产服务配置（先核对用户与路径）
cp /opt/party-building/deploy/party-building.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now party-building
```

### 步骤5：构建前端

```bash
# 问答系统前端
cd /opt/party-building/frontend
npm install
npm run build  # 生成 dist/ 目录

# 台账系统前端
cd /opt/party-building/admin-frontend
npm install
npm run build  # 生成 dist/ 目录
```

### 步骤6：上传 Obsidian 知识库

```bash
# 在本地打包（22000+文件，压缩后约 200-500MB）
cd "G:/桌面/党建问答项目"
tar -czf obsidian-kb.tar.gz "obsidian知识库/"

# 上传到服务器
scp obsidian-kb.tar.gz root@服务器IP:/opt/party-building/

# 在服务器解压
cd /opt/party-building
tar -xzf obsidian-kb.tar.gz
rm obsidian-kb.tar.gz
```

### 步骤7：配置 Nginx

```bash
nano /etc/nginx/sites-available/party-building
```

**Nginx 配置：**
```nginx
# 问答系统（主站）
server {
    listen 80;
    server_name cufeparty.cn;  # 替换为你的域名

    # 前端问答系统
    location / {
        root /opt/party-building/frontend/dist;
        try_files $uri $uri/ /index.html;
    }

    # 台账系统（/admin 路径）
    location /admin {
        alias /opt/party-building/admin-frontend/dist;
        try_files $uri $uri/ /admin/index.html;
    }

    # API 反向代理
    location = /health {
        proxy_pass http://127.0.0.1:8888/health;
        proxy_set_header Host $host;
    }

    location /api/ {
        proxy_pass http://127.0.0.1:8888;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        # SSE 流式响应支持（关键！）
        proxy_buffering off;
        proxy_cache off;
        proxy_read_timeout 300s;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }

    # 上传文件静态服务
    location /uploads/ {
        alias /opt/party-building/backend/backend/uploads/;
    }

    # 前端批量上传会拆分为单文件请求；每篇后端限制20MB
    client_max_body_size 25M;
}

# HTTP → HTTPS 重定向（配置 SSL 后启用）
server {
    listen 80;
    server_name cufeparty.cn;
    return 301 https://$host$request_uri;
}
```

```bash
# 启用站点
ln -s /etc/nginx/sites-available/party-building /etc/nginx/sites-enabled/
nginx -t  # 测试配置
systemctl reload nginx
```

### 步骤8：配置 HTTPS（免费证书）

```bash
# 安装 Certbot
apt install -y certbot python3-certbot-nginx

# 自动获取并配置 SSL 证书
certbot --nginx -d cufeparty.cn

# 自动续期（Certbot 会自动设置定时任务）
certbot renew --dry-run
```

---

## 五、台账系统路径调整

台账系统的 `vite.config.ts` 需要设置 `base: '/admin/'`，然后重新构建：

```typescript
// admin-frontend/vite.config.ts
export default defineConfig({
  base: '/admin/',  // 添加这一行
  plugins: [react(), tailwindcss()],
  // ...
});
```

```bash
cd /opt/party-building/admin-frontend
npm run build  # 重新构建，资源路径会带上 /admin/ 前缀
```

---

## 六、安全加固

### 6.1 防火墙
```bash
ufw allow 22/tcp    # SSH
ufw allow 80/tcp    # HTTP
ufw allow 443/tcp   # HTTPS
ufw deny 8888       # 禁止外部直接访问后端
ufw deny 3306       # 禁止外部访问 MySQL
ufw enable
```

### 6.2 修改管理员密码
首次部署后，立即登录系统修改 admin 密码。

### 6.3 .env 文件权限
```bash
chmod 600 /opt/party-building/backend/backend/.env
```

---

## 七、日常运维命令

```bash
# 查看后端日志
journalctl -u party-building -f

# 重启后端
systemctl restart party-building

# 重启 Nginx
systemctl reload nginx

# 重载 Obsidian 知识库（在系统设置页面点击"重新加载"）

# 数据库备份
mysqldump -u partyapp -p party_building_qa > backup_$(date +%Y%m%d).sql

# 更新代码后重新部署
cd /opt/party-building
git pull
cd frontend && npm run build
cd ../admin-frontend && npm run build
systemctl restart party-building
```

---

## 八、费用估算

| 项目 | 费用 |
|------|------|
| 腾讯云轻量服务器 2C4G | ~70元/月 |
| 域名 .cn | ~10元/首年 |
| HTTPS 证书 | 免费（Let's Encrypt） |
| DeepSeek API | 按量付费（约0.01元/千token） |
| IMA 知识库 | 免费 |
| **月度总计** | **~80元/月** |

---

## 九、快速验证清单

部署完成后逐项检查：

- [ ] 访问 `https://你的域名` 能看到问答系统登录页
- [ ] 登录后能正常对话（SSE 流式回答正常）
- [ ] 访问 `https://你的域名/admin/` 能看到台账系统
- [ ] 台账系统知识库抽屉能打开问答系统
- [ ] 思想汇报审核能上传文件并返回结果
- [ ] 设置页面能配置 Obsidian 路径并加载笔记
- [ ] 手机浏览器访问正常（响应式）
- [ ] HTTPS 证书有效（浏览器无警告）
