// 准确度->跨文件与预处理->引用、拷贝和共享状态

#include "bridge.hpp"

// 跨文件写回引用成员只覆盖一处
int cx_link_mutate_a(int x, int k) {
    cross::Row row{x, x};
    cross::reset(row, k);
    return row.right;
}

int cx_link_mutate_b(int x, int k) {
    cross::Row row{x, x};
    cross::reset(row, k);
    return row.left;
}

// 按值跨单元传递并重排聚合字段
int cx_link_value_a(int x, int k) {
    cross::Row r{x, k};
    auto result = cross::transform(r);
    return result.left;
}

int cx_link_value_b(int x, int k) {
    cross::Row r{x, k};
    auto result = cross::transform(r);
    return result.right;
}

// 库内局部函数和头文件内联函数分辨
int cx_link_static_a(int x, int k) {
    [[maybe_unused]] int a = cross::local_from_header(x, k);
    [[maybe_unused]] int b = cross::local_from_lib(x, k);
    return b;
}

int cx_link_static_b(int x, int k) {
    [[maybe_unused]] int a = cross::local_from_header(x, k);
    [[maybe_unused]] int b = cross::local_from_lib(x, k);
    return a;
}

// 内联变量跨翻译单元共享同一实例
int cx_link_inline_a(int x, int k) {
    cross::total = x;
    [[maybe_unused]] int old = cross::replace(k);
    return cross::total;
}

int cx_link_inline_b(int x, int k) {
    cross::total = x;
    [[maybe_unused]] int old = cross::replace(k);
    return old;
}
