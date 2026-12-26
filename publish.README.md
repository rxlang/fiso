# fiso — FIso 进程间通信库（x-lang 原生扩展）

[![CI](https://github.com/rxlang/fiso/actions/workflows/ci.yml/badge.svg)](https://github.com/rxlang/fiso/actions/workflows/ci.yml)
[![Registry](https://img.shields.io/badge/xen%20registry-%40rxlang%2Ffiso-blue)](https://github.com/rxlang/fiso)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

`fiso` 是面向 [x-lang](https://github.com/rxlang/x-lang) 的高性能 Linux 进程间通信（IPC）原生库，使用 **C++17** 编写，通过 x-lang **ABI 2** 原生扩展接口（`.so`）加载，直接返回操作系统原生文件描述符 / IPC 标识符，便于与 Python、C/C++ 或其它系统工具跨语言互操作。

## 功能一览

- **匿名管道 `pipe` / `pipe2`**：支持标志位、`O_CLOEXEC`、非阻塞管道。
- **命名管道 FIFO**：`mkfifo` 创建、`fifo_open` 支持 `"r"` / `"w"` / `"rw"` 模式字符串与非阻塞超时打开（避免双端启动顺序耦合导致的死锁）。
- **POSIX 消息队列 `mqueue`**：优先级发送/接收、超时等待（`mq_timedsend` / `mq_timedreceive`）、属性查询、`mq_notify` 信号通知、创建/关闭/删除。
- **SysV 消息队列 `msgget`**：按消息类型 `mtype` 发送/接收、`IPC_NOWAIT`、`MSG_NOERROR`、`msgctl` / 状态查询 / `ftok_key`。
- **共享内存 Shared Memory**：POSIX `shm_open` + `mmap` 与 `shm_map_fd`（任意 fd/文件映射），统一句柄管理，支持按偏移读写 `bytes`、读写 `int64`（小端 8 字节）、内存清零、`msync` 同步、SysV `shmget`/`shmat`/`shmctl_rm`。
- **信号量 Semaphore**：POSIX 命名信号量（句柄式，支持带超时的 `sem_timedwait`）与 SysV 信号量集（`semget`/`semop`/`semctl`）。
- **信号 Signal**：`kill` / `sigqueue`（带整型附加值）、信号掩码 `sigprocmask`（支持 `"block"`/`"unblock"`/`"setmask"` 字符串）、`sigpending`、`sigwait`（带超时同步等待信号）、**异步信号安全计数 handler + 安全回调分发**（`on_signal` / `signal_dispatch`）、Linux `signalfd`。
- **Unix domain socket（套接字文件）**：`SOCK_STREAM` / `SOCK_DGRAM` / `SOCK_SEQPACKET`，文件系统路径与 Linux `@` 抽象命名空间、`socketpair`、`sendto`/`recvfrom`，以及 **`SCM_RIGHTS` 文件描述符跨进程传递**。
- **fd 与事件工具**：`read`/`read_exact`/`write`/`write_all`（带毫秒超时）、`poll`、`epoll`、`fcntl`、`flock`（带超时文件锁）、`fstat`、`ftruncate`、`lseek`、`dup`/`dup2`、`set_nonblock`、`close_on_exec`、`fionread`，并导出 **126 个平台常量**。

## 安装

### 从官方 xen 源安装（推荐）

支持平台：`x86_64`、`aarch64`、`armv7`、`x86`、`aarch64-bionic`、`armv7-bionic`（含 Android/Termux bionic；官方源按当前架构自动下载对应单平台包，无需现场编译 C++）。

```bash
xen add @rxlang/fiso
```

### 从 GitHub Release 手动安装

从 [Releases](https://github.com/rxlang/fiso/releases) 下载对应平台的 `.xe`（或包含全部 6 架构的 `-all.xe`）：

```bash
xen install fiso-0.1.0-x86_64.xe
```

### 源码构建

```bash
git clone https://github.com/rxlang/fiso.git
cd fiso
bash scripts/build.sh                 # 只编当前主机架构
bash scripts/build.sh x86_64 aarch64 armv7 x86 aarch64-bionic armv7-bionic   # 交叉编译全部支持架构
```

构建脚本对 glibc 架构动态链接宿主 `libstdc++`（与宿主 `xen` 共享同一套 C++ 运行时与堆分配器；避免插件静态链接第二份 `libstdc++` 引发跨模块内存释放冲突），对 bionic 架构使用 Android NDK `clang++` 并静态链 `libc++`（`-static-libstdc++`，避免依赖包内不携带的 `libc++_shared.so`）；OpenSSL 静态链接进各自 `.so`（配合 `-Wl,--exclude-libs,ALL` 隔离符号）。交叉编译器约定（bionic 需 Android NDK r27c，默认 `/tmp/android-ndk-r27c`，可用 `ANDROID_NDK_ROOT` 覆盖）：

| 架构参数 | C++ 交叉编译器 | strip 工具 |
| --- | --- | --- |
| `x86_64` | `g++`（可用 `CXX_X86_64` 覆盖） | `strip` |
| `aarch64` | `aarch64-linux-gnu-g++` | `aarch64-linux-gnu-strip` |
| `armv7` | `arm-linux-gnueabihf-g++` | `arm-linux-gnueabihf-strip` |
| `x86` | `i686-linux-gnu-g++` | `i686-linux-gnu-strip` |
| `aarch64-bionic` | `$NDK/.../aarch64-linux-android29-clang++` | `$NDK/.../llvm-strip` |
| `armv7-bionic` | `$NDK/.../armv7a-linux-androideabi29-clang++` | `$NDK/.../llvm-strip` |

> Android/bionic 无 POSIX `mqueue` 与 `shm_open`，`mq_*`、`shm_create`、`shm_attach`、`shm_open_fd`、`shm_unlink` 在 bionic 包中保留导出面但调用时抛 `OSError`；其余 pipe/FIFO/SysV IPC/信号/Unix socket 与 `SCM_RIGHTS` 均可用。

## 快速上手

### 1. 匿名管道双向通信

```x
import fiso

r, w = fiso.pipe(fiso.O_CLOEXEC)
fiso.write_all(w, "hello pipe")
assert fiso.read_exact(r, 10).decode() == "hello pipe"
fiso.close(r)
fiso.close(w)
```

### 2. 命名管道 FIFO（超时打开写端，不卡死）

```x
import fiso

path = "/tmp/my_fiso_demo.fifo"
fiso.mkfifo(path, 420)          # 0600
rf = fiso.fifo_open(path, "r", true)   # 非阻塞读端
wf = fiso.fifo_open(path, "w", false, 2000)  # 2 秒内等到读端
fiso.write_all(wf, "fifo-payload")
assert fiso.read(rf, 1024, 1000).decode() == "fifo-payload"
fiso.close(rf)
fiso.close(wf)
fiso.unlink(path)
```

### 3. POSIX 消息队列（带优先级与超时）

```x
import fiso

mq = fiso.mq_open("/demo_mq", fiso.O_RDWR | fiso.O_CREAT, 420, 16, 1024)
fiso.mq_send(mq, "high-priority", 9)
fiso.mq_send(mq, "low-priority", 1)

msg1, prio1 = fiso.mq_receive(mq, 0, 1000)
assert msg1.decode() == "high-priority" and prio1 == 9

fiso.mq_close(mq)
fiso.mq_unlink("/demo_mq")
```

### 4. 共享内存 + 信号量同步

```x
import fiso

s = fiso.shm_create("/demo_shm", 4096)
fiso.shm_write(s, 0, "shared-hello")
fiso.shm_write_i64(s, 1024, 123456789)

sh2 = fiso.shm_attach("/demo_shm", true)   # 另一进程也可用 name attach
assert fiso.shm_read(sh2, 0, 11).decode() == "shared-hello"
assert fiso.shm_read_i64(sh2, 1024) == 123456789

sem = fiso.sem_open("/demo_sem", "rwc", 1, 420)  # 初始值 1
fiso.sem_wait(sem, 1000)
fiso.shm_write(s, 0, "locked!")
fiso.sem_post(sem)

fiso.sem_close(sem)
fiso.sem_unlink("/demo_sem")
fiso.shm_close(s)
fiso.shm_close(sh2)
fiso.shm_unlink("/demo_shm")
```

### 5. 信号安全回调与 sigwait

```x
import fiso

fiso.signal_set_handler(fiso.SIGUSR1)     # 安装异步信号安全计数器（不在信号上下文里跑解释器）
fiso.kill(fiso.getpid(), fiso.SIGUSR1)
fiso.kill(fiso.getpid(), fiso.SIGUSR1)

def on_sig(sig):
    print("caught signal", sig)

n = 0
for i in range(10):
    n = n + fiso.signal_dispatch(on_sig, 16)   # 在当前原生调用期间借用回调，无悬空闭包风险
    if n >= 2:
        break

# 或同步等待：先把 SIGUSR2 加入屏蔽集，再 sigwait（sigqueue 可携带整型 value）
fiso.sigprocmask("block", [fiso.SIGUSR2])
fiso.sigqueue(fiso.getpid(), fiso.SIGUSR2, 777)
info = fiso.sigwait([fiso.SIGUSR2], 1000)  # 超时返回 None，命中返回 {sig, pid, uid, code, value}
if info != None:
    assert info["sig"] == fiso.SIGUSR2 and info["value"] == 777
```

### 6. Unix socket 传递文件描述符（SCM_RIGHTS）

```x
import fiso

a, b = fiso.unix_pair(fiso.SOCK_STREAM, false)
fd = fiso.shm_open_fd("/demo_shm")  # 任意要传递的 fd
fiso.unix_send_fd(a, fd, "FD")
res = fiso.unix_recv_fd(b, 1000)    # {fd: 新fd, data: bytes}
print("received fd:", res["fd"], "payload:", res["data"].decode())
fiso.close(res["fd"])
fiso.close(a)
fiso.close(b)
```

## API 参考（全部为位置参数）

> **约定说明**
> - x-lang ABI 2 原生函数仅支持**位置参数**，可选参数省略时必须从前往后连续传入。
> - `timeout_ms` 默认 `-1` 表示无限等待；非负超时到期时，读取/接收/等待类接口返回 `None`（`read` 的 EOF 返回空 `bytes`，以此区分超时与 EOF）。
> - `bytes` / `str` 参数互通（内部统一按字节处理）。
> - `mq_open` / `sem_open` 等 POSIX 名称中的 `/` 会自动规范化（如 `"demo"` → `"/demo"`）。

### 通用 fd 与事件

| 函数 | 参数签名 | 返回与说明 |
| --- | --- | --- |
| `version` | `()` | 版本字符串 `"0.1.0"` |
| `close` | `(fd)` | 关闭 fd，返回 bool |
| `read` | `(fd, n, timeout_ms=-1)` | 读到最多 n 字节；超时 None；EOF 空 bytes |
| `read_exact` | `(fd, n, timeout_ms=-1)` | 读满 n 字节（EOF 提前结束返回已读部分） |
| `write` / `write_all` | `(fd, data[, timeout_ms])` | 写入字节数 / 全部写完（`write_all` 带超时） |
| `fcntl` | `(fd, cmd, arg=0)` | fcntl 返回值 |
| `set_nonblock` / `close_on_exec` | `(fd, enable=true)` | 设置 `O_NONBLOCK` / `FD_CLOEXEC` |
| `dup` / `dup2` | `(oldfd)` / `(oldfd, newfd)` | 复制 fd |
| `fstat` | `(fd)` | `{size, mode, mtime, ino, nlink}` |
| `ftruncate` | `(fd, length)` | 截断/扩展文件或 shm |
| `lseek` | `(fd, offset, whence=SEEK_SET)` | 新偏移量 |
| `flock` | `(fd, op, timeout_ms=-1)` | 文件锁（`LOCK_SH`/`LOCK_EX`/`LOCK_UN`/`LOCK_NB`），超时返回 false |
| `fionread` | `(fd)` | 当前可读字节数 |
| `poll` | `(fds, timeout_ms=-1)` | `fds` 为 `[fd, ...]` 或 `[[fd, events], ...]`，返回就绪 `[fd, revents]` 列表 |
| `epoll_create` | `()` | epoll fd |
| `epoll_ctl` | `(epfd, op, fd, events=POLLIN)` | `op` 支持 int 或 `"add"`/`"mod"`/`"del"`，返回 bool |
| `epoll_wait` | `(epfd, maxev=64, timeout_ms=-1, eintr_retry=true)` | 就绪 `[[fd, events], ...]` 列表 |

### 管道与 FIFO

| 函数 | 参数签名 | 返回与说明 |
| --- | --- | --- |
| `pipe` / `pipe2` | `(flags=0)` | `[读端fd, 写端fd]`（`pipe` 接受 flags，`pipe_nonblock()` 无参） |
| `pipe_nonblock` | `()` | 非阻塞管道 `[rfd, wfd]` |
| `mkfifo` | `(path, mode=0o600)` | 创建 FIFO 节点，返回 bool |
| `fifo_open` | `(path, flags_or_mode=O_RDONLY, nonblock=false, timeout_ms=-1)` | 打开 FIFO；`flags_or_mode` 可为 int 或 `"r"`/`"w"`/`"rw"` |
| `unlink` | `(path, ignore_missing=false)` | 删除文件/FIFO/套接字文件 |

### POSIX 消息队列与 SysV 消息队列

| 函数 | 参数签名 | 返回与说明 |
| --- | --- | --- |
| `mq_open` | `(name, oflags=O_RDWR\|O_CREAT, mode=0o600, maxmsg=10, msgsize=8192)` | `mqd_t` 整数；`oflags` 也可传 `"rw"`/`"w"`/`"rc"` 等字符串 |
| `mq_send` | `(mqd, data, prio=0, timeout_ms=-1)` | 发送成功返回 true；超时返回 false |
| `mq_receive` | `(mqd, maxsize=0, timeout_ms=-1)` | `[data_bytes, priority]`；超时 `None`（`maxsize<=0` 自动取队列 `msgsize`） |
| `mq_close` / `mq_unlink` | `(mqd)` / `(name)` | 关闭句柄 / 按名删除队列 |
| `mq_getattr` | `(mqd)` | `{flags, maxmsg, msgsize, curmsgs}` |
| `mq_notify` | `(mqd, signo)` | 队列非空时发送信号 `signo` |
| `msgget` | `(key, flags=IPC_CREAT\|0o600)` | SysV 消息队列 `msqid`；`key` 支持 int 或路径字符串（内部 ftok） |
| `ftok_key` | `(path, proj_id=1)` | 生成 `key_t` 整数 |
| `msgsnd` | `(msqid, data, mtype=1, flags=0)` | 发送类型为 `mtype` 的消息，返回 bool |
| `msgrcv` | `(msqid, maxbytes=65536, mtype=0, flags=0)` | `[mtype, data_bytes]`；`IPC_NOWAIT` 无消息或超时返回 `None` |
| `msgctl` | `(msqid, cmd)` | 执行 `IPC_RMID` 等控制命令，返回 bool |
| `msg_stat` | `(msqid)` | `{msqid, byte_max, bytes, messages, ...}` 队列状态字典 |

### 共享内存

| 函数 | 参数签名 | 返回与说明 |
| --- | --- | --- |
| `shm_create` | `(name, size, mode=0o600, excl=false)` | 创建/打开并 mmap 共享内存，返回**整数句柄** |
| `shm_attach` | `(name, writable=true, req_size=0)` | 附加已有 POSIX shm 到 mmap 句柄（`req_size=0` 取文件实际大小） |
| `shm_map_fd` | `(fd, size, writable=true, shared=true, offset=0)` | 映射任意已有 fd（内部 dup fd），返回整数句柄 |
| `shm_open_fd` | `(name, flags=O_RDWR)` | 只执行 `shm_open` 返回原生 fd（配合 `shm_map_fd` 或 SCM_RIGHTS 使用） |
| `shm_read` / `shm_write` | `(h, offset, n)` / `(h, offset, data)` | 读取 bytes / 写入数据返回长度（严格边界检查） |
| `shm_read_i64` / `shm_write_i64` | `(h, offset)` / `(h, offset, value)` | 读写 8 字节整数（适合无锁序号、环形队列头尾指针） |
| `shm_memset` | `(h, offset, value, n)` | 填充字节（value 为 0–255 整数） |
| `shm_size` / `shm_fd` | `(h)` | 映射大小 / 底层 fd |
| `shm_sync` | `(h)` | `msync(MS_SYNC)` 刷盘 |
| `shm_close` | `(h)` | `munmap` 并关闭内部 fd（不删除系统 shm 对象） |
| `shm_unlink` | `(name)` | 按名删除 POSIX shm 对象（已映射方仍可继续使用） |
| `shmget` / `shmat` / `shmctl_rm` | `(key, size, flags=IPC_CREAT\|0o600)` / `(shmid, writable=true)` / `(shmid)` | SysV 共享内存：创建取 id、映射为统一 mmap 句柄、标记删除 |

### 信号量

| 函数 | 参数签名 | 返回与说明 |
| --- | --- | --- |
| `sem_open` | `(name, oflags="rw", value=0, mode=0o600)` | POSIX 命名信号量句柄（int）；`oflags` 支持 `"rw"`、`"w"`、`"r"` 或 `O_CREAT` 位掩码 |
| `sem_wait` | `(h, timeout_ms=-1)` | 等待（P 操作），超时返回 false |
| `sem_post` | `(h, count=1)` | 释放（V 操作）`count` 次，返回 bool |
| `sem_value` | `(h)` | 当前信号量值 |
| `sem_close` / `sem_unlink` | `(h)` / `(name)` | 关闭句柄 / 按名删除命名信号量 |
| `semget` | `(key, nsems, flags=IPC_CREAT\|0o600)` | SysV 信号量集 id |
| `semop` | `(semid, ops)` | 执行 `[ [semnum, op, flag], ... ]` 操作数组（支持 `SEM_UNDO`） |
| `semctl_getval` / `semctl_val` | `(semid, semnum)` | 读取指定信号量当前值 |
| `semctl_setval` | `(semid, semnum, val)` | 设置指定信号量值 |
| `semctl_cmd` | `(semid, semnum, cmd)` | 通用 `semctl` 命令 |

### 信号

| 函数 | 参数签名 | 返回与说明 |
| --- | --- | --- |
| `kill` / `sigqueue` | `(pid, sig)` / `(pid, sig, value)` | 发送普通信号 / `SIGQUEUE` 带附加值信号 |
| `sigprocmask` | `(how, sig_list)` | 屏蔽/解除屏蔽/设置信号集；`how` 可为 `"block"`/`"unblock"`/`"setmask"` 或常量；返回旧掩码列表 |
| `sigpending` | `()` | 当前 pending 信号号列表 |
| `sigwait` | `(sig_list, timeout_ms=-1)` | 同步等待集合内信号到达（内部 `sigtimedwait` 并在返回前恢复原掩码），返回 `{sig, pid, uid, code, value}`；超时返回 `None` |
| `signal_set_handler` | `(sig)` | 安装异步信号安全计数 handler（信号到达只累加计数，不进入 VM） |
| `on_signal` | `(sig[, callback, timeout_ms=1000])` | 不传回调：安装计数 handler；传回调：循环消费已捕获信号并调用 `cb(sig)` 直到超时，返回处理次数 |
| `signal_dispatch` | `(callback, max_per_sig=16)` | 在当前调用内借用 `callback` 分发所有已捕获信号，返回回调次数 |
| `signal_pending` | `()` | 已被计数 handler 捕获但尚未分发的信号号列表 |
| `signal_ignore` / `signal_default` | `(sig)` | 设置 `SIG_IGN` / `SIG_DFL`（不可忽略 `SIGKILL`/`SIGSTOP`） |
| `alarm` | `(seconds)` | `alarm()` 定时发送 `SIGALRM` |
| `signalfd_create` | `(sig_list)` | 创建 Linux `signalfd`（内部屏蔽集合信号），返回 fd |
| `signalfd_read` | `(fd, timeout_ms=-1)` | 读取就绪信号号列表；超时返回 `None` |

### Unix domain socket 与 socketpair

| 函数 | 参数签名 | 返回与说明 |
| --- | --- | --- |
| `unix_socket` | `(type=SOCK_STREAM, nonblock=false)` | 创建 AF_UNIX socket fd（支持 `@name` 抽象地址） |
| `unix_pair` | `(type=SOCK_STREAM, nonblock=false)` | `socketpair` 返回 `[fd1, fd2]` |
| `unix_bind` | `(fd, path)` | 绑定文件路径或 `@抽象名` |
| `unix_listen` | `(fd, backlog=128)` | 监听 |
| `unix_accept` | `(lfd, timeout_ms=-1)` | accept 新连接 fd；超时返回 `None` |
| `unix_connect` | `(fd, path, timeout_ms=-1)` | 连接到对端（支持超时连接） |
| `send` / `recv` | `(fd, data[, flags])` / `(fd, n[, timeout_ms, flags])` | 流式收发字节 |
| `sendto_unix` / `recvfrom_unix` | `(fd, data, path)` / `(fd, n, timeout_ms=-1)` | 数据报收发；`recvfrom_unix` 返回 `[data_bytes, peer_addr_str]` |
| `unix_sockname` / `unix_peername` | `(fd)` | 本端 / 对端地址字符串 |
| `unix_send_fd` | `(sock, passfd, payload="F")` | 通过 `SCM_RIGHTS` 把 `passfd` 发送给对端进程（伴随字节 payload） |
| `unix_recv_fd` | `(sock, timeout_ms=-1)` | 接收 `{fd: 收到的fd（未收到则 -1）, data: payload_bytes}` |

## 设计要点与限制

1. **真实 OS 描述符**：`pipe`/`fifo_open`/`unix_*` 返回的都是真实 `int` fd，可以直接传给另一个原生扩展、外部子进程或 Python 对端；`mqueue` 返回真实 `mqd_t`。
2. **句柄安全**：共享内存与命名信号量内部由 C++ 引用计数句柄表管理，重复 `close` 或句柄失效会抛出 `ValueError`/`OSError` 而非段错误。
3. **信号回调安全**：Unix 信号 handler 内绝不执行 VM 字节码；`signal_set_handler` 只做原子计数，真正的 x-lang 回调在 `on_signal(sig, cb, ...)` 或 `signal_dispatch(cb)` 的**当前原生调用期间**同步借用执行，彻底规避跨调用 `LaxValue*` 包装悬空问题。
4. **无后台线程泄漏**：所有阻塞均基于内核超时系统调用（`mq_timedreceive`、`sem_timedwait`、`poll`/`ppoll`）或 `poll` 前置等待，不依赖不可控的辅助线程。

## 测试

```bash
bash scripts/build.sh x86_64
XEN_BIN=/path/to/xen python3 tests/test_fiso.py
```

测试脚本为**自举式**：自动在临时 `X_HOME` 下执行 `xen pack` 与 `xen install`，拉起多个真实 `xen` 子进程并配合 Python 进程做跨进程、跨语言对拍（覆盖管道、FIFO、POSIX/SysV MQ、POSIX/SysV SHM、POSIX/SysV 信号量、信号 handler/signalfd/sigwait、Unix socket 与 `SCM_RIGHTS` 传递 fd），结束后自动清理临时目录。

## CI 与发布

仓库 `.github/workflows/ci.yml` 配置了完整的 GitHub Actions 流水线：

- **xen 构建**：固定 `rxlang/x-lang` 提交 `aa4d295f6269faba685fb2ce39baa9e43f63b97d` 编译 `xen` 并在各 job 间共享。
- **六架构矩阵构建**（`x86_64`、`aarch64`、`armv7`、`x86`、`aarch64-bionic`、`armv7-bionic`）：
  - `x86_64` 使用系统 `libssl-dev`；其它交叉架构自动构建 OpenSSL 3.0.15 静态库（`scripts/build_openssl_cross.sh`，带 Actions cache），交叉编译 `.so`；bionic 两平台由 Android NDK r27c（API 29，`-static-libstdc++`）编译。
  - 用 `xen pack --single-platform=<arch>` 打包**仅含当前架构 `.so`** 的独立 `.xe`，作为 Actions Artifact 上传。
- **原生测试**：`x86_64` 构建任务在真实 Linux 环境中运行 `tests/test_fiso.py` 跨进程测试。
- **Tag 自动发版**：推送形如 `v0.1.0` 的 tag（需与 `x.mod.json` 的 `version` 一致）时，自动：
  1. 汇总 6 个单平台 `.xe` 并额外生成六合一 `<name>-<ver>-all.xe`；
  2. 创建/更新 GitHub Release 并上传附件（`gh release upload --clobber`）；
  3. 生成 `platform/url/sha256/size` 清单，通过 `xen publish --scope rxlang --republish --urls-json ...` 发布到官方 xen 源（需仓库 Actions Secret `XEN_REGISTRY_TOKEN`）。

## License

MIT — 见 [LICENSE](LICENSE)。
