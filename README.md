# fiso — 纯 C++17 Linux 进程间通信库

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

`fiso` 是高性能 Linux 进程间通信（IPC）静态库，使用 **C++17** 编写，无第三方运行时依赖（仅随仓库附带单头文件 `nlohmann/json`）。它直接返回操作系统原生文件描述符 / IPC 标识符，便于与 C/C++、Python 或其它系统工具跨语言互操作。

## 功能一览

- **匿名管道 `pipe` / `pipe2`**：支持标志位、`O_CLOEXEC`、非阻塞管道。
- **命名管道 FIFO**：`mkfifo` 创建、`fifo_open` 支持 `"r"` / `"w"` / `"rw"` 模式与非阻塞超时打开（避免双端启动顺序耦合导致的死锁）。
- **POSIX 消息队列 `mqueue`**：优先级发送/接收、超时等待、属性查询、`mq_notify` 信号通知、创建/关闭/删除。
- **SysV 消息队列 `msgget`**：按消息类型 `mtype` 发送/接收、`IPC_NOWAIT`、`MSG_NOERROR`、`msgctl` / 状态查询 / `ftok_key`。
- **共享内存 Shared Memory**：POSIX `shm_open` + `mmap` 与 `shm_map_fd`（任意 fd/文件映射），统一句柄管理，支持按偏移读写 `bytes`、读写 `int64`、内存清零、`msync` 同步、SysV `shmget`/`shmat`/`shmctl_rm`。
- **信号量 Semaphore**：POSIX 命名信号量（句柄式，支持带超时的 `sem_timedwait`）与 SysV 信号量集（`semget`/`semop`/`semctl`）。
- **信号 Signal**：`kill` / `sigqueue`（带整型附加值）、信号掩码 `sigprocmask`、信号等待 `sigwait`、异步信号安全计数 handler + 安全回调分发（`on_signal` / `signal_dispatch`）、Linux `signalfd`。
- **Unix domain socket**：`SOCK_STREAM` / `SOCK_DGRAM` / `SOCK_SEQPACKET`，文件系统路径与 Linux `@` 抽象命名空间、`socketpair`、`sendto`/`recvfrom`，以及 **`SCM_RIGHTS` 文件描述符跨进程传递**。
- **fd 与事件工具**：`read`/`read_exact`/`write`/`write_all`（带毫秒超时）、`poll`、`epoll`、`fcntl`、`flock`（带超时文件锁）、`fstat`、`ftruncate`、`lseek`、`dup`/`dup2`、`set_nonblock`、`close_on_exec`、`fionread`。
- 共 **98 个函数 + 126 个平台常量**（`get_const(name)` 可按名查询）。

## 构建

要求：C++17 编译器（g++ / clang++）、Linux glibc、CMake 不需要（自带 Makefile）。

```bash
make              # 生成 build/libfiso.a
make test         # 编译并运行 tests/test.cpp
make examples     # 编译 examples/cpp_demo.cpp 并可用 ./build/demo_fiso 运行
make clean
```

链接时加上 `-lrt -lpthread`：

```bash
g++ -std=c++17 -Iinclude -Ithird_party your_app.cpp build/libfiso.a -lrt -lpthread -o your_app
```

## C++ 用法

只需包含门面头文件 `fiso.hpp`，即可按函数名调用全部导出函数，也可以直接查询平台常量：

```cpp
#include "fiso.hpp"
#include <cassert>

int main() {
    fiso_cpp::init();
    auto fds = fiso_cpp::call("pipe", {fiso_cpp::Value((int64_t)0)});
    int64_t r = (*fds.arr)[0].i, w = (*fds.arr)[1].i;

    fiso_cpp::call("write_all", {fiso_cpp::Value(w), fiso_cpp::Value(std::string("hello"))});
    auto got = fiso_cpp::call("read_exact", {fiso_cpp::Value(r), fiso_cpp::Value((int64_t)5)});
    assert(std::string((const char*)got.bytes->data(), got.bytes->size()) == "hello");

    fiso_cpp::call("close", {fiso_cpp::Value(r)});
    fiso_cpp::call("close", {fiso_cpp::Value(w)});
}
```

| API | 说明 |
| --- | --- |
| `fiso_cpp::call(name, args)` | 按函数名调用导出函数，返回 `xw::Val`；未知函数抛 `xw::NativeError("ValueError", ...)` |
| `fiso_cpp::entries()` | 全部 `(函数名, 函数指针)` 导出表 |
| `fiso_cpp::consts()` | 全部 `(常量名, int64_t 值)` 平台常量表，首次调用时通过 `get_const` 解析并缓存 |
| `fiso_cpp::init()` | 库初始化（幂等） |

`xw::Val` 支持 `none` / `bool` / `int` / `float` / `str` / `list` / `dict` / `tuple` / `bytes`，容器使用 `shared_ptr` 共享；系统调用失败抛 `xw::NativeError`（`type` 为 `OSError` / `TypeError` / `ValueError` 等，`what()` 含错误详情）。所有函数均为**位置参数**，可选参数需从前往后连续传入；超时 `timeout_ms = -1` 表示无限等待。

> Android/bionic 平台无 POSIX `mqueue` 与 `shm_open`，相关函数在 bionic 上会抛 `OSError`；其余 pipe/FIFO/SysV IPC/信号/Unix socket 与 `SCM_RIGHTS` 均可用。

## 与 x-lang 的关系

这三个原生库（`fiso` / `socket` / `openssl`）的同一份 C++ 实现也已直接编入 [x-lang](https://github.com/rxlang/x-lang) 的 `xen` 内置标准库，在 x 代码中可直接 `import fiso` 使用，无需安装 xen 包。本仓库则把实现独立出来，作为纯 C++17 库供其它 C++ 项目直接静态链接使用。

## License

MIT
