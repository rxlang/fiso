// fiso 纯 C++17 单元测试
#include "fiso.hpp"
#include <cassert>
#include <iostream>

int main() {
    fiso_cpp::init();
    assert(fiso_cpp::call("version", {}).s == "0.1.0");
    assert(fiso_cpp::call("get_const", {fiso_cpp::Value(std::string("AF_UNIX"))}).i == 1);
    assert(fiso_cpp::call("get_const", {fiso_cpp::Value(std::string("O_RDWR"))}).i == 2);
    assert(fiso_cpp::consts().size() == 126);

    auto fds = fiso_cpp::call("pipe", {fiso_cpp::Value((int64_t)0)});
    int64_t r = (*fds.arr)[0].i, w = (*fds.arr)[1].i;
    assert(fiso_cpp::call("write_all", {fiso_cpp::Value(w), fiso_cpp::Value(std::string("native pipe"))}).b);
    auto got = fiso_cpp::call("read_exact", {fiso_cpp::Value(r), fiso_cpp::Value((int64_t)11)});
    assert(got.tag == fiso_cpp::Value::BYTES && got.bytes->size() == 11);
    assert(std::string((const char*)got.bytes->data(), got.bytes->size()) == "native pipe");
    fiso_cpp::call("close", {fiso_cpp::Value(r)});
    fiso_cpp::call("close", {fiso_cpp::Value(w)});

    // 结构化错误
    bool caught = false;
    try { fiso_cpp::call("__no_such_fn__", {}); }
    catch (const xw::NativeError& e) { caught = (e.type == "ValueError"); }
    assert(caught);

    std::cout << "FISO TEST PASSED\n";
    return 0;
}
