"""一次性初始化本地 MySQL：建库 + 建 partyapp 账号并授权。

用法（在你本机 Windows 的 Anaconda 环境里执行）：
    D:\Anaconda\python.exe G:\桌面\党建问答项目\System\backend\backend\setup_mysql.py

说明：
    - 用 root 连接（密码取自 .env 的 MYSQL_PASSWORD，与 root 密码一致 = 20020914）。
    - 会创建数据库 party_building_qa（若不存在）。
    - 会创建 partyapp@localhost 与 partyapp@127.0.0.1 两个账号并授权（与 .env 配置对应）。
    - 对已有库/账号是幂等操作，可重复执行，不会破坏数据。
"""

import asyncio
import aiomysql

from app.config import settings

ROOT_USER = "root"
# .env 里 MYSQL_PASSWORD = 20020914，且 root 密码也是 20020914，直接复用
ROOT_PASSWORD = settings.mysql_password

# root 可能只存在于 localhost 或 127.0.0.1，逐个尝试连接
ROOT_HOST_CANDIDATES = [settings.mysql_host, "localhost", "127.0.0.1"]


async def main() -> None:
    conn = None
    last_err = None
    for host in ROOT_HOST_CANDIDATES:
        try:
            conn = await aiomysql.connect(
                host=host,
                port=settings.mysql_port,
                user=ROOT_USER,
                password=ROOT_PASSWORD,
                autocommit=True,
                connect_timeout=5,
            )
            print(f"[ok] 以 root 连接到 MySQL（host={host}）")
            break
        except Exception as e:  # noqa: BLE001
            last_err = e
            print(f"[跳过] root@{host} 连接失败：{e}")

    if conn is None:
        print("\n[错误] 无法用 root 连接 MySQL。可能原因：")
        print("  1) root 密码不是 20020914；")
        print("  2) root 只允许通过 socket/localhost 连接，而本脚本走 TCP。")
        print("解决办法：用 MySQL Workbench 或 mysql 命令行以 root 登录，")
        print("          手动执行同目录下的 setup_mysql.sql 即可。")
        return

    db = settings.mysql_database
    pwd = settings.mysql_password
    try:
        async with conn.cursor() as cur:
            await cur.execute(
                f"CREATE DATABASE IF NOT EXISTS `{db}` "
                f"CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
            print(f"[ok] 数据库已就绪：{db}")

            for host in ("localhost", "127.0.0.1"):
                await cur.execute(
                    f"CREATE USER IF NOT EXISTS 'partyapp'@'{host}' "
                    f"IDENTIFIED BY '{pwd}'"
                )
                await cur.execute(
                    f"GRANT ALL PRIVILEGES ON `{db}`.* TO 'partyapp'@'{host}'"
                )
                print(f"[ok] 已创建/授权 partyapp@{host}")
            await cur.execute("FLUSH PRIVILEGES")
    finally:
        conn.close()

    print("\n初始化完成。现在可以直接运行 run.py 启动服务了。")


if __name__ == "__main__":
    asyncio.run(main())
