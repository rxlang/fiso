// fiso 纯 C++17 示例：无需 x-lang，直接链接 libfiso.a
#include "fiso.hpp"
#include <cassert>
#include <iostream>

int main() {
    fiso_cpp::init();
    std::cout << "fiso version: " << fiso_cpp::call("version", {}).s << "\n";

    // 平台常量
    auto cs = fiso_cpp::consts();
    std::cout << "consts: " << cs.size() << ", O_RDWR=" << fiso_cpp::call("get_const", {fiso_cpp::Value(std::string("O_RDWR"))}).i << "\n";

    // 匿名管道：写 -> 读
    auto fds = fiso_cpp::call("pipe", {fiso_cpp::Value((int64_t)0)});
    assert(fds.tag == fiso_cpp::Value::LIST && fds.arr->size() == 2);
    int64_t r = (*fds.arr)[0].i, w = (*fds.arr)[1].i;
    assert(fiso_cpp::call("write_all", {fiso_cpp::Value(w), fiso_cpp::Value(std::string("hello from C++"))}).b);
    auto got = fiso_cpp::call("read_exact", {fiso_cpp::Value(r), fiso_cpp::Value((int64_t)14)});
    assert(got.tag == fiso_cpp::Value::BYTES && got.bytes->size() == 14);
    assert(std::string((const char*)got.bytes->data(), got.bytes->size()) == "hello from C++");
    fiso_cpp::call("close", {fiso_cpp::Value(r)});
    fiso_cpp::call("close", {fiso_cpp::Value(w)});

    std::cout << "CPP-FISO-OK\n";
    return 0;
}
