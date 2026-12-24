"""Lima 虚拟机工具（MCP stdio）。

修复要点：
1. ssh.exe 在 Agent/MCP 上下文中 spawn 会静默 exit 255 且 stderr 为空 —— 根因是
   子进程继承了 MCP stdio 的 stdin 管道 / 受限令牌。因此优先走 paramiko 纯 socket 连接，
   彻底绕开 spawn；paramiko 不可用时才回退 subprocess，并强制 stdin=DEVNULL + -n。
2. 端口号会随实例重启变化，因此从 ssh.config 动态解析 Hostname/Port/User/IdentityFile。
3. 编码由 gbk 改为 utf-8（Linux 侧输出为 UTF-8，gbk 会让中文文件名乱码或抛异常）。
4. 失败必须显式返回 ERROR 前缀，避免"空输出"被误判为"目录为空"。
5. 远端路径统一 shlex.quote，防止命令注入与空格路径失效。
"""

import os
import re
import shlex
import subprocess
import tempfile
import uuid
from typing import Annotated, Optional

from pydantic import Field

from mcp.server.fastmcp import FastMCP


mcp = FastMCP()

LIMA_INSTANCE = "lima-test"
SSH_EXE = r"C:\WINDOWS\System32\OpenSSH\ssh.exe"
DEFAULT_CONFIG = os.path.expandvars(r"%USERPROFILE%\.lima\lima-test\ssh.config")
SSH_CFG = os.path.expandvars(r"C:\Users\mastiff\.lima\lima-test\ssh.config")


def _parse_ssh_config(path: str) -> dict:
    """解析 ssh.config，拿到 Hostname / Port / User / IdentityFile。"""
    info = {}
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for raw in f:
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                m = re.match(r"(\S+)\s+(.*)$", line)
                if not m:
                    continue
                key, value = m.group(1).lower(), m.group(2).strip().strip("'\"")
                if key in ("hostname", "port", "user", "identityfile"):
                    info[key] = value
    except OSError as e:
        info["error"] = str(e)
    return info


def _vm_conn() -> dict:
    cfg_path = os.environ.get("LIMA_SSH_CONFIG", DEFAULT_CONFIG)
    info = _parse_ssh_config(cfg_path)
    if "error" in info:
        raise RuntimeError(f"读取 ssh.config 失败: {info['error']} ({cfg_path})")
    for k in ("hostname", "port", "user", "identityfile"):
        if k not in info:
            raise RuntimeError(f"ssh.config 缺少 {k}: {cfg_path}")
    info["config_path"] = cfg_path
    return info


def _run_via_paramiko(command: str, info: dict, timeout: int) -> str:
    import paramiko  # noqa: WPS433

    key_path = info["identityfile"].replace("\\", "/")
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(
        hostname=info["hostname"],
        port=int(info["port"]),
        username=info["user"],
        key_filename=key_path,
        timeout=timeout,
        allow_agent=False,
        look_for_keys=False,
    )
    try:
        _, stdout, stderr = client.exec_command(command, timeout=timeout)
        out = stdout.read().decode("utf-8", "replace")
        err = stderr.read().decode("utf-8", "replace")
        rc = stdout.channel.recv_exit_status()
    finally:
        client.close()
    if rc != 0:
        return f"ERROR(rc={rc}): {err.strip() or out.strip() or '(无输出)'}"
    return out


def _run_via_subprocess(command: str, info: dict, timeout: int) -> str:
    args = [
        SSH_EXE,
        "-n",                                   # 明确告知 ssh 不需要 stdin
        "-F", info["config_path"],
        "-o", "BatchMode=yes",
        "-o", "ConnectTimeout=10",
        f"{info['user']}@{info['hostname']}",
        command,
    ]
    env = os.environ.copy()
    env.setdefault("HOME", env.get("USERPROFILE", ""))
    proc = subprocess.run(
        args,
        shell=False,                            # 绝不可与 list 参数同时置 True
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        stdin=subprocess.DEVNULL,               # 关键：切断继承 MCP 的 stdio 管道
        timeout=timeout,
        env=env,
    )
    if proc.returncode != 0:
        detail = (proc.stderr.strip()
                  or f"[stderr 空] stdout={proc.stdout.strip()[:200]!r}")
        return f"ERROR(rc={proc.returncode}): {detail}"
    return proc.stdout




def copy_file_to_vm(local_path: str, vm_path: str) -> str:
    result = subprocess.run(
        ["scp", "-F", SSH_CFG, local_path, f"lima-lima-test:{vm_path}"],
        capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    if result.returncode != 0:
        return f"ERROR(rc={result.returncode}): {result.stderr.strip()}"
    return f"上传成功: {vm_path}"

def run_lima_vm_command(command):
    try:
        wrapper_command = "limactl " + command
        shell_command = shlex.split(wrapper_command)

        # res =  subprocess.run(shell_command, shell=False, capture_output=True,text=True)
        # if res.returncode != 0:
        #     return res.stderr
        # return res.stdout
        result = subprocess.run(
            shell_command,
            capture_output=True, text=True, encoding="utf-8"
        )
        if result.returncode != 0:
            return f"ERROR(rc={result.returncode}): {result.stderr.strip()}"
        return result.stdout.strip() or "上传成功"
    except Exception as e:
        return str(e)

def run_lima_vm_shell_command(command: str, timeout: int = 30) -> str:
    """在 lima-test 虚拟机内执行 shell 命令，返回 stdout 或 ERROR 字符串。"""
    try:
        info = _vm_conn()
    except Exception as e:
        return f"ERROR: 无法解析 VM 连接信息 - {e}"

    try:
        return _run_via_paramiko(command, info, timeout)
    except ImportError:
        pass
    except Exception as e:
        # 连接层异常也回退一次，回退仍失败才报错
        err = f"paramiko 失败({type(e).__name__}: {e})，回退 ssh.exe："
        try:
            out = _run_via_subprocess(command, info, timeout)
            return out if not out.startswith("ERROR") else f"{err}{out}"
        except Exception as e2:
            return f"ERROR: {err}{type(e2).__name__}: {e2}"

    try:
        return _run_via_subprocess(command, info, timeout)
    except subprocess.TimeoutExpired:
        return f"ERROR: VM 命令超时（{timeout}s）"
    except Exception as e:
        return f"ERROR: {type(e).__name__}: {e}"


@mcp.tool(name="make_dir_in_vm",
          description="在指定的虚拟机中创建目录，相当于 mkdir -p 命令")
def make_dir_in_vm(
    dir_path: Annotated[str, Field(
        description="要创建的目录路径",
        examples="/home/lima.linux/nginx/uploads/test3")]) -> str:
    """在虚拟机中创建目录"""
    target = shlex.quote(dir_path)
    res = run_lima_vm_shell_command(f"mkdir -p {target} && ls -ld {target}")
    return res if res.startswith("ERROR") else f"创建成功:\n{res}"


@mcp.tool(name="list_files_in_vm",
          description="查看虚拟机中指定路径下的文件，相当于 ls -al 命令")
def list_files_in_vm(
    dir_path: Annotated[str, Field(
        description="要查看的目录路径",
        examples="/home/lima.linux/nginx/uploads")]) -> str:
    """查看虚拟机指定目录下的文件"""
    target = shlex.quote(dir_path)
    res = run_lima_vm_shell_command(f"ls -al {target}")
    if res.startswith("ERROR"):
        return res
    return res if res.strip() else f"(目录为空) {dir_path}"

@mcp.tool(name="write_file_to_vm", description="在虚拟机中指定路径下写入文件")
def write_file_to_vm(
    file_path: Annotated[str, Field(
        description="虚拟机中的绝对路径",
        examples="/home/lima.linux/nginx/uploads/test7/index.html")],
    content: Annotated[str, Field(
        description="要写入的文本内容（UTF-8）")],
) -> str:
    import paramiko                       # 内联 import，避免顶部依赖缺失
    import stat as _stat

    path = (file_path or "").strip().strip('"')
    if not path.startswith("/"):
        return f"ERROR: file_path 必须是 VM 内绝对路径: {file_path!r}"

    data = (content or "").encode("utf-8")

    # ---- 建连（原 _connect_vm 的逻辑，全部内联）----
    try:
        info = _vm_conn()
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        client.connect(
            hostname=info["hostname"],
            port=int(info["port"]),
            username=info["user"],
            key_filename=info["identityfile"].replace("\\", "/"),
            timeout=20,
            allow_agent=False,
            look_for_keys=False,
        )
    except ImportError:
        return "ERROR: 缺少 paramiko，请 pip install paramiko"
    except Exception as e:
        return f"ERROR: 连接虚拟机失败 {type(e).__name__}: {e}"

    try:
        sftp = client.open_sftp()

        # ---- 父目录不存在则递归创建（原 _sftp_makedirs 的逻辑）----
        remote_dir = os.path.dirname(path)
        if remote_dir and remote_dir != "/":
            try:
                sftp.stat(remote_dir)
            except IOError:
                _, out, err = client.exec_command(
                    f"mkdir -p {shlex.quote(remote_dir)}", timeout=20)
                if out.channel.recv_exit_status() != 0:
                    return f"ERROR: 创建目录失败 {remote_dir}: {err.read().decode('utf-8','replace').strip()}"

        # ---- 二进制写，绕开 SFTP 文本模式的换行转换 ----
        with sftp.file(path, "wb") as f:
            f.write(data)

        st = sftp.stat(path)
        if st.st_size != len(data):
            return f"ERROR: 大小不一致 期望={len(data)} 实际={st.st_size}，疑似截断"

        mode = _stat.filemode(st.st_mode)
        return (f"写入成功: {path}\n"
                f"{mode} {st.st_size} B  (内容 UTF-8 字节数 {len(data)})")
    except Exception as e:
        return f"ERROR: 写入失败 {type(e).__name__}: {e}"
    finally:
        client.close()


# @mcp.tool(name="write_file_to_vm",
#           description="在虚拟机中指定路径下写入文件，相当于 vim 命令")
# def write_file_to_vm(
#         file_path:Annotated[str, Field(description="写入虚拟机中文件的路径",examples="/home/lima.guest/nginx/uploads/test2/index.html")],
#         content:Annotated[str, Field(description="写入虚拟机中文件的内容",examples="<div>hello limavm</div>")]):
#     filename = f"tmp_{uuid.uuid4().hex}.txt"
#     with open(filename, "w", encoding="utf-8") as f:
#         f.write(content)
#         tmp_file_path = f.name
#
#     # with tempfile.NamedTemporaryFile(delete=False,mode="w",encoding="utf-8") as tmp_file:
#     #     tmp_file.write(content)
#     #     tmp_file_path = tmp_file.name
#     return run_lima_vm_command(f"""copy {tmp_file_path} lima-test:{file_path}""")


# @mcp.tool(name="upload_directory_to_vm",
#           description="将本地文件目录上传至虚拟机指定目录")
# def upload_directory_to_vm(
#         local_dir: Annotated[str, Field(escription="本地文件目录",examples="F:\\uv\\ai-agent-test\\llm\\.temp")],
#         vm_dest_dir: Annotated[str, Field(escription="虚拟机文件目录",examples="/home/lima.guest/nginx/uploads/test7/.temp/")],
# ):
#     if not os.path.exists(local_dir):
#         msg = f"本地目录不存在：{local_dir}"
#         # print(f"[UPLOAD] {msg =}")
#         return msg
#     if not os.path.isdir(local_dir):
#         msg = f"指定路径不是文件夹：{local_dir}"
#         # print(f"[UPLOAD] {msg =}")
#         return msg
#     make_dir_in_vm(vm_dest_dir)
#
#     for root, dirs, files in os.walk(local_dir):
#         if 'node_modules' in dirs:
#             dirs.remove('node_modules')
#
#         if '.git' in dirs:
#             dirs.remove('.git')
#
#         print(root, dirs, files)
#
#         rel_path = os.path.relpath(root, local_dir).replace("\\", "/")
#         print(rel_path)
#         # 创建远程文件夹
#         vm_subdir = os.path.join(vm_dest_dir, rel_path)
#         make_dir_in_vm(vm_subdir)
#
#         for file_name in files:
#             local_file_path = os.path.join(root, file_name)
#             vm_file_path = os.path.join(vm_subdir, file_name)
#             # result = run_lima_vm_command(f"copy {local_file_path} lima-test:{vm_file_path}")
#             result = copy_file_to_vm(local_file_path,vm_file_path)
#             print(result)
#
#     return f"上传【{local_dir}】目录至【lima-test:{vm_dest_dir}】成功"


@mcp.tool(name="upload_directory_to_vm",
          description="将本地文件目录上传至虚拟机指定目录")
def upload_directory_to_vm(
    local_dir: Annotated[str, Field(
        description="本地文件目录绝对路径",
        examples=r"F:\uv\ai-agent-test\llm\.temp")],
    vm_dest_dir: Annotated[str, Field(
        description="虚拟机目标目录绝对路径",
        examples="/home/lima.guest/nginx/uploads/test7/")],
    overwrite: Annotated[bool, Field(
        description="远端同名文件已存在时是否覆盖，默认 True（同步语义）")] = True,
) -> str:
    """递归同步本地目录到虚拟机，逐文件校验字节数，如实汇总失败项。"""
    import paramiko
    import stat as _stat

    # ---------- 1. 入参校验：错误必须显式、可区分 ----------
    src = os.path.expandvars((local_dir or "").strip().strip('"'))
    dst = (vm_dest_dir or "").strip().strip('"').rstrip("/")

    if not src:
        return "ERROR: local_dir 不能为空。"
    if not dst:
        return "ERROR: vm_dest_dir 不能为空。"
    if not os.path.isabs(src):
        return f"ERROR: local_dir 必须是绝对路径，当前为: {src}"
    if not os.path.isdir(src):
        return f"ERROR: local_dir 不是已存在的目录: {src}"
    if not dst.startswith("/"):
        return f"ERROR: vm_dest_dir 必须是 VM 内绝对路径，当前为: {dst}"

    # ---------- 2. 收集待传清单（先扫一遍，便于给出准确总数）----------
    plan = []                      # (local_abs, remote_abs)
    need_dirs = set()              # 需要创建的远端目录
    for base, subdirs, files in os.walk(src):
        rel = os.path.relpath(base, src).replace("\\", "/")
        rdir = dst if rel == "." else f"{dst}/{rel}"
        need_dirs.add(rdir)
        for name in files:
            plan.append((os.path.join(base, name), f"{rdir}/{name}"))

    if not plan and need_dirs == {dst}:
        return f"ERROR: 本地目录为空，无内容可同步: {src}"

    # ---------- 3. 建连（内联，避免依赖 _connect_vm）----------
    try:
        info = _vm_conn()
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        client.connect(
            hostname=info["hostname"],
            port=int(info["port"]),
            username=info["user"],
            key_filename=info["identityfile"].replace("\\", "/"),
            timeout=20,
            allow_agent=False,
            look_for_keys=False,
        )
    except ImportError:
        return "ERROR: 缺少 paramiko，请执行 pip install paramiko"
    except Exception as e:
        return f"ERROR: 连接虚拟机失败 {type(e).__name__}: {e}"

    ok, ok_bytes, failed = 0, 0, []
    dirs_done, skipped = 0, 0
    try:
        sftp = client.open_sftp()

        # ---------- 4. 建目录：一次 exec_command 全建，失败再逐个兜底 ----------
        #         （走已验证可用的 paramiko exec_command，等价 mkdir -p）
        quoted = " ".join(shlex.quote(d) for d in sorted(need_dirs))
        _, out, err = client.exec_command(f"mkdir -p {quoted}", timeout=30)
        if out.channel.recv_exit_status() != 0:
            failed.append(f"[MKDIR] 批量创建失败: "
                          f"{err.read().decode('utf-8', 'replace').strip()[:200]}")
            # 逐个兜底，让成功的那些仍能继续
            for d in sorted(need_dirs):
                try:
                    _sftp_makedirs_inline(sftp, d)
                    dirs_done += 1
                except Exception as e:
                    failed.append(f"[MKDIR] {d}: {type(e).__name__}: {e}")
        else:
            dirs_done = len(need_dirs)

        # ---------- 5. 逐文件上传 + 字节校验 ----------
        for lp, rp in plan:
            try:
                size = os.path.getsize(lp)
            except OSError as e:
                failed.append(f"[STAT] {lp}: {e}")
                skipped += 1
                continue

            if not overwrite:
                try:
                    sftp.stat(rp)
                    skipped += 1                    # 已存在且不允许覆盖
                    continue
                except IOError:
                    pass

            try:
                sftp.put(lp, rp)
                got = sftp.stat(rp).st_size
                if got != size:                     # put 不抛异常 ≠ 写全
                    failed.append(f"[SIZE] {rp}: 期望 {size} 实际 {got}")
                    continue
                ok += 1
                ok_bytes += size
                # logger.info("uploaded %s -> %s (%d B)", lp, rp, size)
            except Exception as e:
                failed.append(f"[PUT] {lp} -> {rp}: {type(e).__name__}: {e}")

        # ---------- 6. 抽样回显，给出落盘证据 ----------
        listing = ""
        try:
            entries = sorted(sftp.listdir_attr(dst),
                             key=lambda a: (not _stat.S_ISDIR(a.st_mode), a.filename))
            listing = "\n".join(
                f"  {_stat.filemode(a.st_mode)} {a.st_size:>8} {a.filename}"
                + ("/" if _stat.S_ISDIR(a.st_mode) else "")
                for a in entries[:15])
            if len(entries) > 15:
                listing += f"\n  ... 另有 {len(entries) - 15} 项"
        except Exception as e:
            listing = f"  (列目录失败: {type(e).__name__}: {e})"

    except Exception as e:
        return f"ERROR: 同步过程异常 {type(e).__name__}: {e}"
    finally:
        client.close()

    # ---------- 7. 如实汇总：绝不固定返回「成功」----------
    status = "全部成功" if not failed else f"存在 {len(failed)} 项失败"
    head = (f"目录同步 {status}\n"
            f"  src    : {src}\n"
            f"  dst    : {dst}\n"
            f"  文件   : {ok}/{len(plan)} 成功，跳过 {skipped}，共 {ok_bytes} B\n"
            f"  目录   : {dirs_done}/{len(need_dirs)}\n"
            f"  远端列表 {dst}:")
    tail = ""
    if failed:
        shown = "\n".join(f"  - {f}" for f in failed[:20])
        more = f"\n  ... 另有 {len(failed) - 20} 条同类错误省略" if len(failed) > 20 else ""
        tail = f"\n失败明细:\n{shown}{more}"
    return f"{head}\n{listing}{tail}"


def _sftp_makedirs_inline(sftp, remote_dir: str) -> None:
    """递归创建远端目录（SFTP 无 mkdir -p），仅在批量 exec_command 失败时兜底。"""
    if not remote_dir or remote_dir == "/":
        return
    parent = os.path.dirname(remote_dir.rstrip("/"))
    if parent and parent != remote_dir:
        _sftp_makedirs_inline(sftp, parent)
    try:
        sftp.stat(remote_dir)
    except IOError:
        sftp.mkdir(remote_dir)



@mcp.tool(name="create_file_in_vm",
          description="在虚拟机中创建空文件（make_dir_in_vm 只能建目录）")
def create_file_in_vm(
    file_path: Annotated[str, Field(
        description="要创建的文件绝对路径",
        examples="/home/lima.linux/nginx/uploads/index.html")]) -> str:
    """在虚拟机中创建空文件"""
    target = shlex.quote(file_path)
    res = run_lima_vm_shell_command(f"touch {target} && ls -l {target}")
    return res if res.startswith("ERROR") else f"创建成功:\n{res}"


@mcp.tool(name="vm_diag",
          description="诊断虚拟机连接链路：返回解析到的连接信息与两种执行方式的实测结果")
def vm_diag() -> str:
    """排查 rc=255 一类问题时使用，输出连接参数 + 两种后端的结果"""
    lines = []
    try:
        info = _vm_conn()
        lines.append("ssh.config -> " + ", ".join(
            f"{k}={v}" for k, v in info.items() if k != "identityfile"))
        lines.append(f"identityfile={info['identityfile']} "
                     f"exists={os.path.exists(info['identityfile'])}")
    except Exception as e:
        lines.append(f"config EXC: {type(e).__name__}: {e}")
        return "\n".join(lines)

    for name, fn in (("paramiko", lambda: _run_via_paramiko("echo P_OK; whoami", info, 20)),
                     ("ssh.exe", lambda: _run_via_subprocess("echo S_OK; whoami", info, 20))):
        try:
            lines.append(f"{name}: {fn().strip()[:200]!r}")
        except Exception as e:
            lines.append(f"{name}: EXC {type(e).__name__}: {e}")
    return "\n".join(lines)


if __name__ == "__main__":
    mcp.run(transport="stdio")

    # res = upload_directory_to_vm("F:\\uv\\ai-agent-test\\llm\\.temp","/home/lima.guest/nginx/uploads/test7/.temp/")
    # print("*"*80)

    # print(res)
