"""开发启动入口：python run.py

端口与主机可通过环境变量覆盖：
    PORT=8000 python run.py
    HOST=0.0.0.0 python run.py   # 需要监听公网网卡时

注意：默认端口为 8888（8000 常被 SillyTavern 等占用）。
前端 vite.config.ts 的 proxy target 也默认指向 8888，两边对齐。
"""
import os
import socket
import sys

import uvicorn


def _port_in_use(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1)
        try:
            s.bind((host, port))
            return False
        except OSError:
            return True


def _pick_port(default: int) -> int:
    """若默认端口被占用，自动尝试几个备选端口。"""
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", default))
    if not _port_in_use(host, port):
        return port
    # 默认端口被占用，尝试备选
    for alt in (8000, 8001, 8888, 9000, 9777, 7777):
        if not _port_in_use(host, alt):
            print(f"[run] 端口 {port} 被占用，自动改用 {alt}", flush=True)
            return alt
    print(f"[run] 找不到可用端口，请用 PORT=xxxx python run.py 指定", flush=True)
    sys.exit(1)


if __name__ == "__main__":
    host = os.getenv("HOST", "127.0.0.1")           # 生产用 NSSM 注入 HOST=0.0.0.0
    port = _pick_port(8888)
    reload = os.getenv("RELOAD", "false").lower() == "true"   # 生产为 false
    print(f"[run] 启动服务: http://{host}:{port}  (文档: http://{host}:{port}/docs)", flush=True)
    print(f"[run] 前端 proxy 默认指向 8888，如端口变化请同步修改 vite.config.ts", flush=True)
    uvicorn.run(
        "app.main:app",
        host=host,
        port=port,
        reload=reload,
        reload_dirs=["app"] if reload else None,
        log_level="info",
    )
