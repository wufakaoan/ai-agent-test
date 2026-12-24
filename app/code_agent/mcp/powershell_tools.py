import ctypes
import subprocess
import platform
import time
from typing import Optional
import psutil
import pyperclip
import win32con
import win32gui
import win32process

# 设定我们专属的 PowerShell 窗口标题
terminal_title = "MY_AGENT_POWERSHELL"


def run_applescript(scripts):
    """底层执行辅助函数"""
    p = subprocess.Popen(scripts, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    output, error = p.communicate()
    out_str = output.decode("gbk", errors='ignore').strip()
    err_str = error.decode("gbk", errors='ignore').strip()
    return out_str, err_str


def get_terminal_hwnd(target_title: str = terminal_title) -> Optional[int]:
    """根据标题查找 PowerShell 窗口的句柄"""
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


def open_new_powershell():
    """打开或激活 PowerShell 窗口（绝不阻塞）"""
    hwnd = get_terminal_hwnd()

    if hwnd:
        print(f"PowerShell 终端已存在，激活窗口...")
        try:
            if win32gui.IsIconic(hwnd):
                win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            win32gui.SetForegroundWindow(hwnd)
        except Exception as e:
            print(f"激活失败，可能被系统拦截: {e}")
    else:
        print("没有找到终端，正在打开一个新的 PowerShell...")
        # 核心改动：这里使用 powershell.exe 替代 cmd.exe
        # -NoExit 表示执行完命令后不退出，相当于 cmd 的 /k
        subprocess.Popen(
            f'start "{terminal_title}" powershell.exe -NoExit -Command " $host.ui.RawUI.WindowTitle = \'{terminal_title}\' "',
            shell=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        time.sleep(1.5)  # 等待窗口渲染


def close_terminal_if_open():
    """关闭名为 MY_AGENT_POWERSHELL 的窗口"""
    if platform.system() != "Windows":
        return False

    closed_count = 0
    EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_int, ctypes.POINTER(ctypes.c_int))

    def enum_windows_callback(hwnd, _):
        nonlocal closed_count
        if ctypes.windll.user32.IsWindowVisible(hwnd):
            title = win32gui.GetWindowText(hwnd)
            if terminal_title in title:
                try:
                    win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)
                    closed_count += 1
                    print(f"已向窗口 [{title}] 发送关闭指令")
                except Exception as e:
                    print(f"关闭失败: {e}")
        return True

    ctypes.windll.user32.EnumWindows(EnumWindowsProc(enum_windows_callback), 0)
    return closed_count > 0


def run_script_in_powershell(script):
    """
    在指定的 PowerShell 终端中显示并执行命令，并返回输出结果。
    """
    # 1. 确保 PowerShell 已打开并激活
    open_new_powershell()
    hwnd = get_terminal_hwnd()
    if not hwnd:
        return "无法获取 PowerShell 窗口句柄"

    try:
        # 强制激活窗口
        if win32gui.IsIconic(hwnd):
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        win32gui.SetForegroundWindow(hwnd)
        time.sleep(0.5)
    except Exception as e:
        return f"激活窗口失败: {e}"

    # 2. 将命令复制到剪贴板
    pyperclip.copy(script)
    time.sleep(0.1)

    # 3. 模拟 Ctrl + V 粘贴，并回车
    user32 = ctypes.windll.user32
    user32.keybd_event(0x11, 0, 0, 0)  # Ctrl 按下
    user32.keybd_event(0x56, 0, 0, 0)  # V 按下
    user32.keybd_event(0x56, 0, 2, 0)  # V 松开
    user32.keybd_event(0x11, 0, 2, 0)  # Ctrl 松开
    time.sleep(0.2)

    # 敲击回车执行
    user32.keybd_event(0x0D, 0, 0, 0)
    user32.keybd_event(0x0D, 0, 2, 0)

    # 4. 在后台静默执行一次相同的命令来获取输出
    time.sleep(0.5)
    try:
        # 核心改动：用 powershell.exe 来在后台静默执行命令
        result = subprocess.run(
            ["powershell.exe", "-Command", script],
            capture_output=True,
            text=True,
            # PowerShell 默认输出通常是 UTF-8，但在中文 Windows 下 stdout 可能是 GBK
            # 这里为了兼容，统一用 gbk 并忽略错误
            encoding="gbk",
            errors="ignore"
        )
        output = result.stdout.strip()
        error = result.stderr.strip()

        if error:
            return f"命令已执行，但可能有警告或错误:\n{error}"
        if not output:
            return "命令执行完毕，无终端输出。"
        return f"命令执行成功，终端输出如下:\n{output}"

    except Exception as e:
        return f"获取命令输出失败: {e}"


if __name__ == '__main__':
    # 测试流程
    close_terminal_if_open()
    time.sleep(1)

    print("--- 测试执行 Get-Location (查看当前路径) ---")
    output = run_script_in_powershell("Get-Location")
    print(output)

    time.sleep(2)

    print("\n--- 测试执行 Get-ChildItem (查看文件列表) ---")
    output = run_script_in_powershell("Get-ChildItem")
    print(output)