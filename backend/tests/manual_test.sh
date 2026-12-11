#!/usr/bin/env bash
# 手动接口测试脚本（bash + curl）
# 用法: bash tests/manual_test.sh
# 前置: 后端已启动在 localhost:8000
set -e
BASE="http://localhost:8000"

echo "===== 1. 健康检查 ====="
curl -s "$BASE/health" | python -m json.tool

echo ""
echo "===== 2. 管理员登录 ====="
ADMIN_TOKEN=$(curl -s -X POST "$BASE/api/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin123456"}' | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
echo "admin token: ${ADMIN_TOKEN:0:20}..."

echo ""
echo "===== 3. 注册普通用户 ====="
curl -s -X POST "$BASE/api/auth/register" \
  -H "Content-Type: application/json" \
  -d '{"username":"demo_user","password":"demo123456"}' | python -m json.tool || echo "(用户可能已存在)"

echo ""
echo "===== 4. 普通用户登录 ====="
USER_TOKEN=$(curl -s -X POST "$BASE/api/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"username":"demo_user","password":"demo123456"}' | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
echo "user token: ${USER_TOKEN:0:20}..."

echo ""
echo "===== 5. 当前用户信息 ====="
curl -s "$BASE/api/auth/me" -H "Authorization: Bearer $USER_TOKEN" | python -m json.tool

echo ""
echo "===== 6. 创建会话 ====="
SESSION_ID=$(curl -s -X POST "$BASE/api/chat/sessions" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $USER_TOKEN" \
  -d '{"title":"测试对话"}' | python -c "import sys,json;print(json.load(sys.stdin)['id'])")
echo "session id: $SESSION_ID"

echo ""
echo "===== 7. 知识来源状态 ====="
curl -s "$BASE/api/knowledge/sources" -H "Authorization: Bearer $USER_TOKEN" | python -m json.tool

echo ""
echo "===== 8. 知识库检索测试 ====="
curl -s "$BASE/api/knowledge/search?q=党的建设&top_k=3" \
  -H "Authorization: Bearer $USER_TOKEN" | python -m json.tool

echo ""
echo "===== 9. 流式对话（SSE）====="
echo "发送问题：你好，请介绍一下你自己"
curl -N -X POST "$BASE/api/chat/sessions/$SESSION_ID/messages" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $USER_TOKEN" \
  -d '{"content":"你好，请介绍一下你自己","use_knowledge":false,"use_web_search":false}'

echo ""
echo ""
echo "===== 10. 上传 TXT 文件 ====="
echo "这是一段测试知识内容，用于验证文件上传与解析。" > /tmp/test_kb.txt
curl -s -X POST "$BASE/api/upload/file" \
  -H "Authorization: Bearer $USER_TOKEN" \
  -F "file=@/tmp/test_kb.txt" | python -m json.tool

echo ""
echo "===== 11. 查看会话历史 ====="
curl -s "$BASE/api/chat/sessions/$SESSION_ID/messages" \
  -H "Authorization: Bearer $USER_TOKEN" | python -m json.tool

echo ""
echo "===== 12. 管理员列出用户 ====="
curl -s "$BASE/api/users" -H "Authorization: Bearer $ADMIN_TOKEN" | python -m json.tool

echo ""
echo "===== 测试完成 ====="
