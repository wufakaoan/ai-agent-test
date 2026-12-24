import pymysql
from sshtunnel import SSHTunnelForwarder
from mcp.server.fastmcp import FastMCP


mcp = FastMCP()

SSH_CONFIG = {
    "ssh_host": "127.0.0.1",
    "ssh_port": 62238,
    "ssh_user": "lima",
    "ssh_pkey": r"C:\Users\mastiff\.lima\_config\user",
}

MYSQL_CONFIG = {
    "host": "127.0.0.1",
    "port": 3306,
    "user": "root",
    "password": "mastiff",
    "charset": "utf8mb4",
    "connect_timeout": 10,
}

DEFAULT_DATABASE = "test"

_tunnel = None


def get_connection(database: str = None):
    """
    建立 SSH 隧道并返回 MySQL 连接。
    database 不传时默认使用 DEFAULT_DATABASE（test）。
    """
    global _tunnel

    # 如果已有隧道且存活，直接复用；否则新建
    if _tunnel is None or not _tunnel.is_active:
        _tunnel = SSHTunnelForwarder(
            (SSH_CONFIG["ssh_host"], SSH_CONFIG["ssh_port"]),
            ssh_username=SSH_CONFIG["ssh_user"],
            ssh_pkey=SSH_CONFIG["ssh_pkey"],
            remote_bind_address=(MYSQL_CONFIG["host"], MYSQL_CONFIG["port"]),
        )
        _tunnel.start()

    db = database or DEFAULT_DATABASE

    try:
        conn = pymysql.connect(
            host="127.0.0.1",
            port=_tunnel.local_bind_port,
            user=MYSQL_CONFIG["user"],
            password=MYSQL_CONFIG["password"],
            database=db,
            charset=MYSQL_CONFIG["charset"],
            connect_timeout=MYSQL_CONFIG["connect_timeout"],
        )
        return conn
    except Exception as e:
        return f"mysql connection error: {e}"


def execute_query(command: str, database: str = None, params=None):
    """
    执行查询。database 不传默认用 test。
    返回字典列表，或错误字符串。
    """
    conn = get_connection(database)
    if not isinstance(conn, pymysql.connections.Connection):
        return conn

    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cursor:
            cursor.execute(command, params or ())
            result = cursor.fetchall()
            return result
    finally:
        conn.close()



@mcp.tool(name="mysql_list_databases",
          description="列举mysql中包含哪些数据库")
def mysql_list_databases():
    result = execute_query("SHOW DATABASES", database="mysql")  # 系统库一定存在
    if isinstance(result, str):
        return result
    return [row["Database"] for row in result]


@mcp.tool(name="mysql_list_tables",
          description="获取指定数据库中的所有表，默认数据库:test")
def mysql_list_tables(database: str = None):
    """
    列出指定库的表。database 不传默认用 test。
    """
    db = database or DEFAULT_DATABASE
    result = execute_query(f"SHOW TABLES ", database=db)
    if isinstance(result, str):
        return result
    return [list(row.values())[0] for row in result]


if __name__ == "__main__":
    mcp.run(transport="stdio")

    # print("databases:", mysql_list_databases())
    # print("tables in test:", mysql_list_tables())          # 默认 test
    # print("tables in mysql:", mysql_list_tables("mysql"))  # 指定 mysql