#!/usr/bin/env python3
"""fiso 全功能跨进程测试：多 xen 进程 + Python 对端真实互操作。"""
import os
import platform
import shutil
import signal
import subprocess
import sys
import tempfile
import time

XEN = os.environ.get("XEN_BIN") or shutil.which("xen") or "/workspace/x-lang/build/native/xen"
PKG_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ARCH = {"x86_64": "x86_64", "amd64": "x86_64", "aarch64": "aarch64", "arm64": "aarch64",
        "armv7l": "armv7", "i686": "x86", "i386": "x86"}.get(platform.machine(), "x86_64")


def _bootstrap_xhome():
    so = os.path.join(PKG_DIR, ".c++", ARCH, "fiso.so")
    if not os.path.isfile(so):
        subprocess.run(["bash", os.path.join(PKG_DIR, "scripts", "build.sh"), ARCH], check=True)
    xh = tempfile.mkdtemp(prefix="fiso_xhome_")
    env = dict(os.environ, X_HOME=xh)
    xe = os.path.join(xh, "fiso.xe")
    subprocess.run([XEN, "pack", PKG_DIR, f"--single-platform={ARCH}", "-o", xe],
                   env=env, check=True, capture_output=True, text=True, timeout=120)
    subprocess.run([XEN, "install", xe], env=env, check=True, capture_output=True, text=True, timeout=120)
    return xh


X_HOME = _bootstrap_xhome()
work = tempfile.mkdtemp(prefix="fiso_test_")
env_base = dict(os.environ, X_HOME=X_HOME)

procs = []


def run_script(name, body, extra_env=None, timeout=25):
    p = os.path.join(work, name + ".x")
    with open(p, "w", encoding="utf-8") as f:
        f.write("import fiso\nimport os\n" + body)
    e = dict(env_base)
    if extra_env:
        e.update({k: str(v) for k, v in extra_env.items()})
    r = subprocess.run([XEN, "run", p], env=e, capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise AssertionError(f"{name} failed rc={r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}")
    return r.stdout.strip()


def spawn(name, body, extra_env=None, pass_fds=()):
    p = os.path.join(work, name + ".x")
    with open(p, "w", encoding="utf-8") as f:
        f.write("import fiso\nimport os\n" + body)
    e = dict(env_base)
    if extra_env:
        e.update({k: str(v) for k, v in extra_env.items()})
    proc = subprocess.Popen([XEN, "run", p], env=e, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, pass_fds=pass_fds)
    procs.append(proc)
    return proc


def join_ok(proc, expect=None, timeout=20):
    out, err = proc.communicate(timeout=timeout)
    if proc.returncode != 0:
        raise AssertionError(f"worker failed rc={proc.returncode}\nstdout:\n{out}\nstderr:\n{err}")
    if expect is not None and expect not in out:
        raise AssertionError(f"expected '{expect}' not in output:\n{out}\nstderr:\n{err}")
    return out.strip()


try:
    # 0. 基本导入、常量、单进程 pipe 与超时
    out = run_script("t0", """
assert fiso.AF_UNIX > 0 and fiso.O_NONBLOCK > 0 and fiso.O_CREAT > 0
p = fiso.pipe()
assert fiso.write_all(p[1], "hello fiso")
assert fiso.fionread(p[0]) == len("hello fiso")
b = fiso.read_exact(p[0], 10, 1000)
assert b.decode() == "hello fiso"
t0 = fiso.read(p[0], 10, 60)
assert t0 == None
fiso.close(p[0])
fiso.close(p[1])
p2 = fiso.pipe_nonblock()
fiso.write(p2[1], "ab")
r = fiso.poll([p2[0]], 100)
assert len(r) == 1 and r[0][0] == p2[0]
fiso.close(p2[0]); fiso.close(p2[1])
print("T0 OK")
""")
    assert "T0 OK" in out, out
    print("[PASS] 基础导入/常量/pipe/poll/超时")

    # 1. 继承 fd 跨进程管道（与 Python 对端）
    pa_r, pa_w = os.pipe()
    pb_r, pb_w = os.pipe()
    p = spawn("pipe_reader", f"""
n = fiso.read_exact({pa_r}, 11, 3000)
assert n.decode() == "from-python"
fiso.write_all({pb_w}, "from-xen")
fiso.close({pa_r}); fiso.close({pb_w})
print("PIPE IPC OK")
""", pass_fds=(pa_r, pb_w))
    os.close(pa_r)
    os.close(pb_w)
    time.sleep(0.1)
    os.write(pa_w, b"from-python")
    os.close(pa_w)
    got = b""
    while len(got) < 8:
        chunk = os.read(pb_r, 8 - len(got))
        if not chunk:
            break
        got += chunk
    os.close(pb_r)
    join_ok(p, "PIPE IPC OK")
    assert got == b"from-xen", got
    print("[PASS] 跨进程匿名管道 (Python <-> xen fd 继承)")

    # 2. FIFO 跨进程双向通信
    fifo_path = os.path.join(work, "test.fifo")
    out = run_script("fifo_writer_setup", f"""
assert fiso.mkfifo({fifo_path!r} and "{fifo_path}", 384)
assert os.path.exists("{fifo_path}")
print("mkfifo ok")
""")
    # 同时启动读进程和写进程
    reader = spawn("fifo_r", f"""
fd = fiso.fifo_open("{fifo_path}", "r", false, 4000)
s = fiso.read_exact(fd, len("hello-over-fifo"), 4000).decode()
fiso.close(fd)
assert s == "hello-over-fifo"
print("FIFO R OK")
""")
    time.sleep(0.15)
    wout = run_script("fifo_w", f"""
fd = fiso.fifo_open("{fifo_path}", "w", false, 4000)
assert fiso.write_all(fd, "hello-over-fifo")
fiso.close(fd)
print("FIFO W OK")
""")
    join_ok(reader, "FIFO R OK")
    assert "FIFO W OK" in wout
    os.unlink(fifo_path)
    print("[PASS] 命名管道 FIFO 跨进程互操作")

    # 3. POSIX 消息队列（跨进程 + 优先级 + 超时）
    mqn = "/fiso_test_mq_" + str(os.getpid())
    rcv = spawn("mq_rcv", f"""
mqd = fiso.mq_open("{mqn}", "rwc", 384, 10, 8192)
a = fiso.mq_getattr(mqd)
assert a["msgsize"] == 8192
import time
time.sleep(0.4)
r1 = fiso.mq_receive(mqd, 0, 5000)
r2 = fiso.mq_receive(mqd, 0, 5000)
assert r1[0].decode() == "urgent" and r1[1] == 9, str(r1)
assert r2[0].decode() == "normal" and r2[1] == 1, str(r2)
to = fiso.mq_receive(mqd, 0, 100)
assert to == None
fiso.mq_close(mqd)
print("MQ RCV OK")
""")
    time.sleep(0.15)
    snd = run_script("mq_snd", f"""
mqd = fiso.mq_open("{mqn}", "w", 384)
fiso.mq_send(mqd, "normal", 1, 1000)
fiso.mq_send(mqd, "urgent", 9, 1000)
fiso.mq_close(mqd)
print("MQ SND OK")
""")
    assert "MQ SND OK" in snd
    join_ok(rcv, "MQ RCV OK")
    out = run_script("mq_unl", f"""
fiso.mq_unlink("{mqn}")
print("unlinked")
""")
    print("[PASS] POSIX mqueue 跨进程、优先级与超时")

    # 4. SysV 消息队列
    sysvk = 0x45000 + (os.getpid() % 10000)
    out = run_script("sysv_mq", f"""
qid = fiso.msgget({sysvk}, fiso.IPC_CREAT + 384)
assert qid >= 0
assert fiso.msgsnd(qid, "m1", 1, 0)
assert fiso.msgsnd(qid, "m2", 2, 0)
st = fiso.msg_stat(qid)
assert st["qnum"] == 2
r = fiso.msgrcv(qid, 100, 2, 0)
assert r[0] == 2 and r[1].decode() == "m2"
r2 = fiso.msgrcv(qid, 100, 0, 0)
assert r2[0] == 1 and r2[1].decode() == "m1"
fiso.msgctl(qid, fiso.IPC_RMID)
print("SYSV MQ OK")
""")
    assert "SYSV MQ OK" in out
    print("[PASS] SysV 消息队列")

    # 5. POSIX 共享内存 + 命名信号量跨进程互斥（4 进程 x 150 次自增）
    shmn = "/fiso_test_shm_" + str(os.getpid())
    semn = "/fiso_test_sem_" + str(os.getpid())
    run_script("shm_init", f"""
h = fiso.shm_create("{shmn}", 4096, 384)
s = fiso.sem_open("{semn}", "c", 1)
fiso.shm_write(h, 0, "INIT")
fiso.shm_write_i64(h, 64, 0)
fiso.shm_close(h)
fiso.sem_close(s)
print("init ok")
""")
    kids = []
    for k in range(4):
        kids.append(spawn(f"shm_kid_{k}", f"""
h = fiso.shm_attach("{shmn}", true)
assert h >= 0
s = fiso.sem_open("{semn}", "c", 1)
for i in range(150):
    assert fiso.sem_wait(s, 5000)
    v = fiso.shm_read_i64(h, 64)
    fiso.shm_write_i64(h, 64, v + 1)
    fiso.sem_post(s)
# 非阻塞超时语义：对方持有 sem 时等待超时返回 false
fiso.sem_close(s)
hr = fiso.shm_attach("{shmn}", false)
ro_err = false
try:
    fiso.shm_write_i64(hr, 64, 1)
except OSError as e:
    ro_err = true
assert ro_err
fiso.shm_close(hr)
print("kid ok")
"""))
    for k in kids:
        join_ok(k, "kid ok")
    out = run_script("shm_check", f"""
h = fiso.shm_attach("{shmn}")
assert fiso.shm_size(h) == 4096
assert fiso.shm_read(h, 0, 4).decode() == "INIT"
v = fiso.shm_read_i64(h, 64)
assert v == 600
fiso.shm_close(h)
fiso.shm_unlink("{shmn}")
fiso.sem_unlink("{semn}")
print("FINAL=", v)
""")
    assert "600" in out, out
    # SysV shm
    sysv_shm_key = 0x46000 + (os.getpid() % 10000)
    out = run_script("sysv_shm", f"""
sid = fiso.shmget({sysv_shm_key}, 1024, fiso.IPC_CREAT + 384)
h = fiso.shmat(sid)
fiso.shm_write(h, 0, "sysv-shm")
fiso.shm_close(h)
h2 = fiso.shmat(sid)
assert fiso.shm_read(h2, 0, 8).decode() == "sysv-shm"
fiso.shm_close(h2)
fiso.shmctl_rm(sid)
print("SYSV SHM OK")
""")
    assert "SYSV SHM OK" in out
    print("[PASS] POSIX 共享内存跨进程互斥(4进程x150=600) + SysV 共享内存")

    # 6. SysV 信号量 semop
    out = run_script("sysv_sem", f"""
semid = fiso.semget({0x47000 + (os.getpid() % 10000)}, 1, fiso.IPC_CREAT + 384)
assert fiso.semctl_setval(semid, 0, 1)
assert fiso.semop(semid, [[0, -1, 0]])
assert fiso.semctl_getval(semid, 0) == 0
assert not fiso.semop(semid, [[0, -1, fiso.IPC_NOWAIT]])
assert fiso.semop(semid, [[0, 1, 0]])
fiso.semctl_cmd(semid, 0, fiso.IPC_RMID)
print("SYSV SEM OK")
""")
    assert "SYSV SEM OK" in out
    print("[PASS] SysV 信号量 semop/semctl")

    # 7. 信号：sigwait 跨进程、sigqueue 值、安全回调 dispatch、signalfd
    sig_worker = spawn("sig_waiter", f"""
old = fiso.sigprocmask("block", [fiso.SIGUSR1])
info = fiso.sigwait([fiso.SIGUSR1], 5000)
assert info != None and info["sig"] == fiso.SIGUSR1
fiso.sigprocmask("unblock", [fiso.SIGUSR1])
# sigqueue 值测试
old2 = fiso.sigprocmask("block", [fiso.SIGUSR2])
print("READY_SIG")
import sys
""", )
    # sig_waiter 已阻塞 SIGUSR1，等待它输出后由 Python 发信号
    # 改用 Python 轮询进程存活并发信号（就绪通过短暂等待）
    time.sleep(0.35)
    os.kill(sig_worker.pid, signal.SIGUSR1)
    join_ok(sig_worker)
    print("[PASS] sigwait 跨进程接收 Python 发来的信号")

    # 统一脚本内测试 sigqueue + on_signal + signal_dispatch + signalfd
    sig_script = """
# 测试 sigqueue 携带整数值（fork 子进程向自身发，或用另一个线程/进程）
# 用当前进程内阻塞 + sigqueue 自发 + sigtimedwait 立即消费
fiso.sigprocmask("block", [fiso.SIGUSR2])
fiso.sigqueue(fiso.getpid(), fiso.SIGUSR2, 777)
info = fiso.sigwait([fiso.SIGUSR2], 2000)
assert info["value"] == 777

hits = []
def handler(s):
    hits.append(s)

assert fiso.on_signal(fiso.SIGWINCH)
fiso.kill(fiso.getpid(), fiso.SIGWINCH)
fiso.kill(fiso.getpid(), fiso.SIGWINCH)
pend = fiso.signal_pending()
assert fiso.SIGWINCH in pend
n = 0
for i in range(50):
    n = n + fiso.signal_dispatch(handler)
    if len(hits) >= 2:
        break
assert len(hits) == 2
fiso.signal_default(fiso.SIGWINCH)

sfd = fiso.signalfd_create([fiso.SIGURG])
fiso.sigprocmask("block", [fiso.SIGURG])
fiso.kill(fiso.getpid(), fiso.SIGURG)
got = fiso.signalfd_read(sfd, 2000)
assert got != None and fiso.SIGURG in got
fiso.close(sfd)
print("SIG ALL OK")
"""
    # 注意 fiso 顶层没有 import 列表字面量语法差异，直接运行
    out = run_script("sig_all", sig_script)
    assert "SIG ALL OK" in out, out
    print("[PASS] sigqueue 值传递、on_signal 安全回调 dispatch、signalfd")

    # 8. Unix domain socket（套接字文件）跨进程 echo + SCM_RIGHTS 文件描述符传递
    spath = os.path.join(work, "uds.sock")
    srv = spawn("uds_srv", f"""
import time
srv = fiso.unix_socket(fiso.SOCK_STREAM)
fiso.unlink("{spath}", true)
fiso.unix_bind(srv, "{spath}")
assert fiso.unix_sockname(srv) == "{spath}"
fiso.unix_listen(srv, 16)
c = fiso.unix_accept(srv, 5000)
assert c != None
msg = fiso.recv(c, 100, 5000)
fiso.send(c, msg)
# 通过 SCM_RIGHTS 把管道读端交给客户端
p = fiso.pipe()
fiso.write_all(p[1], "fd-payload")
assert fiso.unix_send_fd(c, p[0], "FD") > 0
import time
time.sleep(0.3)
fiso.close(p[0]); fiso.close(p[1]); fiso.close(c); fiso.close(srv)
fiso.unlink("{spath}")
print("UDS SRV OK")
""")
    # client 带重试连接，支持服务端尚在启动
    cli = spawn("uds_cli", f"""
import time
fd = fiso.unix_socket(fiso.SOCK_STREAM)
connected = false
for i in range(80):
    try:
        fiso.unix_connect(fd, "{spath}", 500)
        connected = true
        break
    except OSError as e:
        time.sleep(0.03)
assert connected
assert fiso.unix_peername(fd) == "{spath}"
fiso.send(fd, "uds-echo")
back = fiso.recv(fd, 100, 3000)
assert back.decode() == "uds-echo"
r = fiso.unix_recv_fd(fd, 3000)
assert r != None and r["fd"] >= 0
data = fiso.read_exact(r["fd"], len("fd-payload"), 3000).decode()
assert data == "fd-payload"
fiso.close(r["fd"])
fiso.close(fd)
print("UDS CLI OK")
""")
    join_ok(srv, "UDS SRV OK")
    join_ok(cli, "UDS CLI OK")

    # abstract namespace + unix_pair + dgram
    out = run_script("uds_misc", """
a = fiso.unix_socket(fiso.SOCK_STREAM)
b = fiso.unix_socket(fiso.SOCK_STREAM)
fiso.unix_bind(a, "@fiso_abs_" + str(fiso.getpid()))
fiso.unix_listen(a, 4)
fiso.unix_connect(b, "@fiso_abs_" + str(fiso.getpid()), 1000)
c = fiso.unix_accept(a, 1000)
fiso.send(b, "abs")
assert fiso.recv(c, 10, 1000).decode() == "abs"
fiso.close(a); fiso.close(b); fiso.close(c)

pr = fiso.unix_pair()
assert fiso.send(pr[0], "pair") == 4
assert fiso.recv(pr[1], 4, 500).decode() == "pair"
fiso.close(pr[0]); fiso.close(pr[1])

d1 = fiso.unix_socket(fiso.SOCK_DGRAM)
d2 = fiso.unix_socket(fiso.SOCK_DGRAM)
p1 = "/tmp/fiso_dg1_" + str(fiso.getpid())
p2 = "/tmp/fiso_dg2_" + str(fiso.getpid())
fiso.unlink(p1, true); fiso.unlink(p2, true)
fiso.unix_bind(d1, p1); fiso.unix_bind(d2, p2)
fiso.sendto_unix(d2, "dg-hello", p1)
r = fiso.recvfrom_unix(d1, 100, 1000)
assert r[0].decode() == "dg-hello" and r[1] == p2
fiso.close(d1); fiso.close(d2); fiso.unlink(p1); fiso.unlink(p2)
print("UDS MISC OK")
""")
    assert "UDS MISC OK" in out, out
    print("[PASS] Unix domain socket 文件/抽象命名空间/SCM_RIGHTS 跨进程传 fd/dgram")

    print("\nALL FISO MULTI-PROCESS TESTS PASSED")
finally:
    for p in procs:
        if p.poll() is None:
            p.kill()
    shutil.rmtree(work, ignore_errors=True)
    shutil.rmtree(X_HOME, ignore_errors=True)
