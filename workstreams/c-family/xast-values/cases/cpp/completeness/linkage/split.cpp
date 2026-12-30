// 完整度->跨文件与预处理->声明、定义和显式实例化

#include "bridge.hpp"

// 另一个源文件定义的同名重载
int cx_link_overload_a(int x, int k) {
    return cross::select(long(x), k);
}

int cx_link_overload_b(int x, int k) {
    return cross::select(x, k);
}

// 头文件提供默认实参而实现位于源文件
int cx_link_default_a(int x, int k) {
    (void)k;
    return cross::scale(x);
}

int cx_link_default_b(int x, int k) {
    return cross::scale(x, 0) + k;
}

// extern template 在单独单元显式实例化
int cx_link_instance_a(int x, int k) {
    [[maybe_unused]] cross::Row a{x, k};
    [[maybe_unused]] cross::Row b{k, x};
    return cross::project<int>(a);
}

int cx_link_instance_b(int x, int k) {
    [[maybe_unused]] cross::Row a{x, k};
    [[maybe_unused]] cross::Row b{k, x};
    return cross::project<int>(b);
}

// 特化声明写在头文件而定义位于另一单元
int cx_link_special_a(int x, int k) {
    cross::Row row{x, k};
    return cross::by_tag(1L, row);
}

int cx_link_special_b(int x, int k) {
    cross::Row row{x, k};
    return cross::by_tag(1, row);
}
