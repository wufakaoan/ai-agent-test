import ctypes
import os
import subprocess
import platform
import time
from typing import Optional
from mcp.server.fastmcp import FastMCP
import psutil
import pyperclip
import win32con
import win32gui
import win32process

terminal_title = "MY_AGENT_TERMINAL"

mcp = FastMCP()

def run_applescript(scripts):

    p = subprocess.Popen(scripts, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    output, error = p.communicate()
    out_str = output.decode("gbk", errors='ignore').strip()
    err_str = error.decode("gbk", errors='ignore').strip()
    return out_str, err_str


@mcp.tool(name="close_terminal_if_open",description="关闭终端应用程序")
def close_terminal_if_open():

    if platform.system() != "Windows":
        return False

    closed_count = 0

    # 用 ctypes 安全遍历窗口
    EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_int, ctypes.POINTER(ctypes.c_int))

    def enum_windows_callback(hwnd, _):
        nonlocal closed_count
        if ctypes.windll.user32.IsWindowVisible(hwnd):
            title = win32gui.GetWindowText(hwnd)
            # 精准匹配标题
            if terminal_title in title:
                try:
                    # 发送关闭消息（如同点击右上角 X）
                    win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)
                    closed_count += 1
                    print(f"已向窗口 [{title}] 发送关闭指令")
                except Exception as e:
                    print(f"关闭失败: {e}")
        return True

    ctypes.windll.user32.EnumWindows(EnumWindowsProc(enum_windows_callback), 0)

    return closed_count > 0


def get_all_terminal_window_ids():
    """获取所有打开的终端窗口和进程信息"""
    terminals = []
    # 定义回调函数，用于遍历所有窗口
    def enum_windows_callback(hwnd, _):
        # 1. 只处理可见的、有标题的窗口
        if win32gui.IsWindowVisible(hwnd):
            title = win32gui.GetWindowText(hwnd)
            if title:  # 有标题说明是能看到界面的窗口
                # 2. 获取该窗口的进程 PID
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                if pid > 0:
                    try:
                        # 3. 用 psutil 获取进程名
                        proc = psutil.Process(pid)
                        proc_name = proc.name()

                        # 4. 匹配常见的终端进程名
                        # 包含 cmd.exe, powershell.exe, 以及 Windows Terminal 的进程 (WindowsTerminal.exe)
                        terminal_keywords = ['cmd.exe', 'powershell.exe', 'windowsterminal.exe', 'pwsh.exe']

                        if proc_name.lower() in terminal_keywords:
                            terminals.append({
                                "hwnd": hwnd,  # 窗口句柄（用于激活或关闭）
                                "pid": pid,  # 进程 ID
                                "name": proc_name,  # 进程名称
                                "title": title  # 窗口标题
                            })
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        pass
        return True

    # 开始遍历系统所有窗口
    win32gui.EnumWindows(enum_windows_callback, None)
    return terminals


@mcp.tool(name="open_new_terminal",description="打开/激活终端")
def open_new_terminal():
    """打开或激活终端窗口（绝不阻塞）"""
    hwnd = get_terminal_hwnd()

    if hwnd:
        print(f"终端已存在，激活窗口...")
        try:
            if win32gui.IsIconic(hwnd):
                win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            win32gui.SetForegroundWindow(hwnd)
        except Exception as e:
            print(f"激活失败，可能被系统拦截: {e}")
    else:
        print("没有找到终端，正在打开一个新的...")
        # 注意：这里绝对不能用 p.communicate()，必须用 DEVNULL 让它静默在后台启动
        subprocess.Popen(
            f'start "{terminal_title}" cmd /k "title {terminal_title}"',
            shell=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        # 等待窗口渲染完毕
        time.sleep(1.5)



def get_terminal_hwnd(target_title: str = terminal_title) -> Optional[int]:
    """根据标题查找终端窗口的句柄"""
    if platform.system() != "Windows":
        return None

    found_hwnd = None
    EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_int, ctypes.POINTER(ctypes.c_int))

    def enum_windows_callback(hwnd, _):
        nonlocal found_hwnd
        if ctypes.windll.user32.IsWindowVisible(hwnd):
            title = win32gui.GetWindowText(hwnd)
            if target_title in title:
                found_hwnd = hwnd
                return False
        return True

    ctypes.windll.user32.EnumWindows(EnumWindowsProc(enum_windows_callback), 0)
    return found_hwnd

@mcp.tool(name="run_script_in_terminal",description="在终端中运行脚本")
def run_script_in_terminal(script):
    """
        在指定的终端中显示并执行命令，并返回输出结果。
        采用 剪贴板粘贴 + 后台管道抓取 方案，绝不乱码、不建临时文件。
        """
    # 1. 确保终端已打开并激活
    open_new_terminal()
    hwnd = get_terminal_hwnd()
    if not hwnd:
        return "无法获取终端窗口句柄"

    try:
        # 强制激活窗口
        if win32gui.IsIconic(hwnd):
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        win32gui.SetForegroundWindow(hwnd)
        time.sleep(0.5)  # 等待焦点切换
    except Exception as e:
        return f"激活窗口失败: {e}"

    # 2. 将命令复制到剪贴板
    pyperclip.copy(script)
    time.sleep(0.1)

    # 3. 模拟 Ctrl + V 粘贴，并回车
    user32 = ctypes.windll.user32
    # 按下 Ctrl
    user32.keybd_event(0x11, 0, 0, 0)
    # 按下 V
    user32.keybd_event(0x56, 0, 0, 0)
    # 松开 V
    user32.keybd_event(0x56, 0, 2, 0)
    # 松开 Ctrl
    user32.keybd_event(0x11, 0, 2, 0)
    time.sleep(0.2)

    # 敲击回车执行
    user32.keybd_event(0x0D, 0, 0, 0)
    user32.keybd_event(0x0D, 0, 2, 0)

    # 4. 在后台静默执行一次相同的命令来获取输出（不新建文件，直接拿管道）
    # 等待一小会儿，让终端里的命令开始跑，避免抢资源
    time.sleep(0.5)
    # script = f'title {terminal_title} & {script}'
    try:
        result = subprocess.run(
            script,
            shell=True,
            capture_output=True,
            text=True,
            encoding="gbk",
            errors="ignore"
        )
        output = result.stdout.strip()
        error = result.stderr.strip()

        if error:
            return f"命令已执行，但可能有警告或错误:\n{error}"
        if not output:
            return "命令执行完毕，无终端输出（或该命令本身无输出）。"
        return f"命令执行成功，终端输出如下:\n{output}"

    except Exception as e:
        return f"获取命令输出失败: {e}"

@mcp.tool(name="get_terminal_full_text",description="获取终端文本")
def get_terminal_full_text(script):
    """
        获取终端的历史记录
        """
    pass



if __name__ == '__main__':
    mcp.run(transport="stdio")
    # close_terminal_if_open()
    # time.sleep(1)
    # terminals = open_new_terminal()
    # print(terminals)
    # output = run_script_in_terminal("dir")
    # print(output)
    # resp = get_terminal_full_text("script")
    # print(resp)

