import platform
import subprocess
import shlex
from typing import Annotated

from mcp.server.fastmcp import FastMCP
from pydantic import Field

mcp = FastMCP()


@mcp.tool(name="run_shell",description="run a shell command")
def run_shell_command(command:Annotated[str,Field(description="shell command will be executed",examples="ls -a")]) -> str:
    try:
        args = shlex.split(command,comments=True)
        print("="*30)
        print(args)
        print("="*30)
        if args[0] == "rm":
            raise Exception("不允许使用rm")

        res =  subprocess.run(command, shell=True, capture_output=True,text=True,encoding="gbk")
        if res.returncode != 0:
            return res.stderr
        return res.stdout
    except Exception as e:
        return str(e)

def run_shell_command_by_popen(commands):
    p = subprocess.Popen(commands,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True, shell=True)
    stdout,stderr  = p.communicate()
    if stdout:
        return stdout
    else:
        return stderr

if __name__ == '__main__':
    # comm = "dir *tools* > test.txt #查看文件" if platform.system() == "Windows" else "ls"
    # ret = run_shell_command(comm)
    # ret = run_shell_command_by_popen(comm)
    # print(ret)
    mcp.run(transport="stdio")