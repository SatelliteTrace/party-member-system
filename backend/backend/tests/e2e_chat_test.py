"""端到端对话测试脚本

用法：
    D:\\Anaconda\\python.exe tests/e2e_chat_test.py

测试流程：登录 → 创建会话 → 发送问题 → 实时打印流式回复 → 查看历史
"""
import json
import sys
import time

import requests

BASE = "http://127.0.0.1:8000"


def main():
    # 1. 登录
    print("=" * 60)
    print("步骤 1：管理员登录")
    r = requests.post(
        f"{BASE}/api/auth/login",
        json={"username": "admin", "password": "admin123456"},
        timeout=10,
    )
    assert r.status_code == 200, f"登录失败: {r.text}"
    token = r.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    print(f"  登录成功，角色: {r.json()['role']}")

    # 2. 创建会话
    print("\n步骤 2：创建新会话")
    r = requests.post(
        f"{BASE}/api/chat/sessions",
        json={"title": "端到端测试"},
        headers=headers,
        timeout=10,
    )
    assert r.status_code == 201, f"创建会话失败: {r.text}"
    session_id = r.json()["id"]
    print(f"  会话 ID: {session_id}")

    # 3. 知识源状态
    print("\n步骤 3：知识源状态")
    r = requests.get(f"{BASE}/api/knowledge/sources", headers=headers, timeout=10)
    sources = r.json()
    print(f"  IMA 知识库: {'已配置' if sources['ima']['configured'] else '未配置'}")
    print(f"  Obsidian: {'已配置' if sources['obsidian']['configured'] else '未配置'}")
    print(f"  网页搜索域名: {sources['web_search']['domains']}")

    # 4. 发送问题（流式）
    question = "你好，请用三句话介绍一下你自己，并说明你能帮我做什么。"
    print("\n" + "=" * 60)
    print("步骤 4：发送问题（流式对话）")
    print(f"  问题: {question}")
    print("-" * 60)
    print("  回答: ", end="", flush=True)

    t0 = time.time()
    full_answer = ""
    sources_received = []

    with requests.post(
        f"{BASE}/api/chat/sessions/{session_id}/messages",
        json={
            "content": question,
            "use_knowledge": False,   # IMA/Obsidian 未配置，先测纯对话
            "use_web_search": False,
        },
        headers=headers,
        stream=True,
        timeout=120,
    ) as resp:
        resp.raise_for_status()
        event_type = None
        for line in resp.iter_lines(decode_unicode=True):
            if not line:
                continue
            if line.startswith("event:"):
                event_type = line[6:].strip()
            elif line.startswith("data:"):
                data_str = line[5:].strip()
                try:
                    data = json.loads(data_str)
                except json.JSONDecodeError:
                    continue

                if event_type == "retrieval":
                    sources_received = data.get("chunks", [])
                elif event_type == "token":
                    piece = data.get("content", "")
                    full_answer += piece
                    print(piece, end="", flush=True)
                elif event_type == "done":
                    print()
                    msg_id = data.get("message_id")
                    print(f"  [完成，消息 ID: {msg_id}]")
                elif event_type == "error":
                    print(f"\n  [错误] {data.get('message')}")

    elapsed = time.time() - t0
    print(f"  耗时: {elapsed:.2f}s，回答字数: {len(full_answer)}")

    if sources_received:
        print(f"\n  本次引用的知识来源 ({len(sources_received)} 条):")
        for s in sources_received:
            print(f"    - [{s.get('source')}] {s.get('title')}  {s.get('url','')}")

    # 5. 查看历史消息
    print("\n" + "=" * 60)
    print("步骤 5：查看会话历史消息")
    r = requests.get(
        f"{BASE}/api/chat/sessions/{session_id}/messages",
        headers=headers,
        timeout=10,
    )
    msgs = r.json()
    for m in msgs:
        role = m["role"]
        content = m["content"][:80] + ("..." if len(m["content"]) > 80 else "")
        print(f"  [{role}] {content}")

    # 6. 多轮对话测试（带上下文）
    print("\n" + "=" * 60)
    print("步骤 6：多轮对话测试（验证上下文记忆）")
    q2 = "我刚才让你用几句话介绍的？请只回答数字。"
    print(f"  问题: {q2}")
    print("  回答: ", end="", flush=True)
    answer2 = ""
    with requests.post(
        f"{BASE}/api/chat/sessions/{session_id}/messages",
        json={"content": q2, "use_knowledge": False, "use_web_search": False},
        headers=headers,
        stream=True,
        timeout=120,
    ) as resp:
        for line in resp.iter_lines(decode_unicode=True):
            if line and line.startswith("data:"):
                try:
                    data = json.loads(line[5:].strip())
                    if data.get("type") == "token":
                        print(data.get("content", ""), end="", flush=True)
                        answer2 += data.get("content", "")
                except json.JSONDecodeError:
                    pass
    print()

    print("\n" + "=" * 60)
    print("测试完成！")
    print(f"  会话 ID: {session_id}")
    print(f"  可在 Swagger UI 查看完整历史: http://127.0.0.1:8000/docs")
    print("=" * 60)


if __name__ == "__main__":
    try:
        main()
    except requests.exceptions.ConnectionError:
        print("\n[错误] 无法连接到 http://127.0.0.1:8000")
        print("请先启动后端服务: cd backend && python run.py")
        sys.exit(1)
