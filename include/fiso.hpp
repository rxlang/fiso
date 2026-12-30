#pragma once
// fiso.hpp - fiso 纯 C++17 库的门面头文件
#include "xwrap.hpp"

#include <cstdint>
#include <string>
#include <utility>
#include <vector>

// 核心库入口（由 src/fiso.cpp 实现）
const std::vector<std::pair<const char*, XwNativeFn>>& fisoNativeEntries();

namespace fiso_cpp {

using Value = xw::Val;
using NativeFn = XwNativeFn;
using EntryList = std::vector<std::pair<const char*, NativeFn>>;

// 导出函数表
inline const EntryList& entries() { return ::fisoNativeEntries(); }

// 库初始化（忽略 SIGPIPE、初始化 OpenSSL 等；可重复调用）
inline void init() {
}

// 按函数名调用；未知函数抛 xw::NativeError("ValueError", ...)
inline Value call(const char* fnName, std::vector<Value> args) {
    NativeFn fn = nullptr;
    for (auto& [n, f] : entries()) {
        if (n && std::string(n) == fnName) { fn = f; break; }
    }
    if (!fn) throw xw::NativeError("ValueError", std::string("未知函数: ") + (fnName ? fnName : ""));
    std::vector<XwVal*> ptrs;
    ptrs.reserve(args.size());
    for (auto& a : args) ptrs.push_back(new xw::Val(std::move(a)));
    XwVal* ret = fn(nullptr, ptrs.data(), (int)ptrs.size(), nullptr);
    for (auto* p : ptrs) delete p;
    Value out = ret ? std::move(*ret) : Value();
    delete ret;
    return out;
}

// 平台常量表（共 126 项），通过 get_const 延迟解析并缓存
inline const std::vector<std::pair<const char*, int64_t>>& consts() {
    static std::vector<std::pair<const char*, int64_t>> table = {
        {"O_RDONLY", 0},
        {"O_WRONLY", 0},
        {"O_RDWR", 0},
        {"O_CREAT", 0},
        {"O_EXCL", 0},
        {"O_NONBLOCK", 0},
        {"O_TRUNC", 0},
        {"O_APPEND", 0},
        {"O_CLOEXEC", 0},
        {"O_SYNC", 0},
        {"F_GETFL", 0},
        {"F_SETFL", 0},
        {"F_GETFD", 0},
        {"F_SETFD", 0},
        {"F_DUPFD", 0},
        {"F_SETLK", 0},
        {"F_SETLKW", 0},
        {"F_RDLCK", 0},
        {"F_WRLCK", 0},
        {"F_UNLCK", 0},
        {"FD_CLOEXEC", 0},
        {"F_OK", 0},
        {"R_OK", 0},
        {"W_OK", 0},
        {"X_OK", 0},
        {"SEEK_SET", 0},
        {"SEEK_CUR", 0},
        {"SEEK_END", 0},
        {"LOCK_SH", 0},
        {"LOCK_EX", 0},
        {"LOCK_NB", 0},
        {"LOCK_UN", 0},
        {"PROT_READ", 0},
        {"PROT_WRITE", 0},
        {"PROT_EXEC", 0},
        {"PROT_NONE", 0},
        {"MAP_SHARED", 0},
        {"MAP_PRIVATE", 0},
        {"MAP_ANONYMOUS", 0},
        {"IPC_CREAT", 0},
        {"IPC_EXCL", 0},
        {"IPC_NOWAIT", 0},
        {"IPC_RMID", 0},
        {"IPC_SET", 0},
        {"IPC_STAT", 0},
        {"MSG_NOERROR", 0},
        {"MSG_COPY", 0},
        {"GETVAL", 0},
        {"SETVAL", 0},
        {"GETPID", 0},
        {"GETNCNT", 0},
        {"GETZCNT", 0},
        {"SEM_UNDO", 0},
        {"AF_UNIX", 0},
        {"AF_LOCAL", 0},
        {"SOCK_STREAM", 0},
        {"SOCK_DGRAM", 0},
        {"SOCK_SEQPACKET", 0},
        {"SOCK_NONBLOCK", 0},
        {"SOCK_CLOEXEC", 0},
        {"SCM_RIGHTS", 0},
        {"SOL_SOCKET", 0},
        {"SO_PASSCRED", 0},
        {"MSG_OOB", 0},
        {"MSG_PEEK", 0},
        {"MSG_DONTWAIT", 0},
        {"MSG_NOSIGNAL", 0},
        {"POLLIN", 0},
        {"POLLPRI", 0},
        {"POLLOUT", 0},
        {"POLLERR", 0},
        {"POLLHUP", 0},
        {"POLLNVAL", 0},
        {"SIGHUP", 0},
        {"SIGINT", 0},
        {"SIGQUIT", 0},
        {"SIGILL", 0},
        {"SIGTRAP", 0},
        {"SIGABRT", 0},
        {"SIGBUS", 0},
        {"SIGFPE", 0},
        {"SIGKILL", 0},
        {"SIGUSR1", 0},
        {"SIGSEGV", 0},
        {"SIGUSR2", 0},
        {"SIGPIPE", 0},
        {"SIGALRM", 0},
        {"SIGTERM", 0},
        {"SIGSTKFLT", 0},
        {"SIGCHLD", 0},
        {"SIGCONT", 0},
        {"SIGSTOP", 0},
        {"SIGTSTP", 0},
        {"SIGTTIN", 0},
        {"SIGTTOU", 0},
        {"SIGURG", 0},
        {"SIGXCPU", 0},
        {"SIGXFSZ", 0},
        {"SIGVTALRM", 0},
        {"SIGPROF", 0},
        {"SIGWINCH", 0},
        {"SIGIO", 0},
        {"SIGPWR", 0},
        {"SIGSYS", 0},
        {"SIGRTMIN", 0},
        {"SIGRTMAX", 0},
        {"NSIG", 0},
        {"SIG_BLOCK", 0},
        {"SIG_UNBLOCK", 0},
        {"SIG_SETMASK", 0},
        {"SA_RESTART", 0},
        {"SA_NOCLDSTOP", 0},
        {"SA_NODEFER", 0},
        {"EINTR", 0},
        {"EAGAIN", 0},
        {"EWOULDBLOCK", 0},
        {"ETIMEDOUT", 0},
        {"ENXIO", 0},
        {"ENOENT", 0},
        {"EPERM", 0},
        {"EACCES", 0},
        {"EEXIST", 0},
        {"EBADF", 0},
        {"EINVAL", 0},
        {"EPIPE", 0},
        {"ECONNRESET", 0},
    };
    static bool resolved = false;
    if (!resolved) {
        init();
        resolved = true;
        for (auto& [k, v] : table) {
            Value r = call("get_const", {Value(std::string(k))});
            if (r.isInt()) v = r.i;
        }
    }
    return table;
}

} // namespace fiso_cpp
