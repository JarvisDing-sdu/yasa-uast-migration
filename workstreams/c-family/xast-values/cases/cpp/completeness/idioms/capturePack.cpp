// 完整度->现代 C++ 惯用法->可变参数闭包与展开

#include <utility>
#include <tuple>

namespace {
template <class... T> auto snapshot(T... args) {
    return [... n = args] { return (n + ... + 0); };
}

template <class... T> auto refs(T &...args) {
    return [&...n = args] { return (n + ... + 0); };
}

template <class... T> auto transform(T... v) {
    return [... n = (v + 1)](int gain) { return gain * (n + ... + 0); };
}

template <class... T> auto select(T... v) {
    return [v...]<int I>() { return std::get<I>(std::tuple{v...}); };
}
} // namespace

// 按值初始化捕获包与按引用初始化捕获包
int cx_pack_lam_snapshot_a(int x, int k) {
    int a = x, b = k;
    [[maybe_unused]] auto f = snapshot(a, b);
    [[maybe_unused]] auto g = refs(a, b);
    a = k;
    return f();
}

int cx_pack_lam_snapshot_b(int x, int k) {
    int a = x, b = k;
    [[maybe_unused]] auto f = snapshot(a, b);
    [[maybe_unused]] auto g = refs(a, b);
    a = k;
    return g();
}

// 同一对象多次出现在引用参数包
int cx_pack_lam_alias_a(int x, int k) {
    int a = k, b = k;
    [[maybe_unused]] auto f = refs(a, a);
    [[maybe_unused]] auto g = refs(b, b);
    a = x;
    return f();
}

int cx_pack_lam_alias_b(int x, int k) {
    int a = k, b = k;
    [[maybe_unused]] auto f = refs(a, a);
    [[maybe_unused]] auto g = refs(b, b);
    a = x;
    return g();
}

// 初始化捕获展开时逐项计算表达式
int cx_pack_lam_operation_a(int x, int k) {
    auto f = transform(x, k, 1);
    return f(0);
}

int cx_pack_lam_operation_b(int x, int k) {
    auto f = transform(x, k, 1);
    return f(2);
}

// 包捕获和模板 lambda 索引共同决定结果
int cx_pack_lam_get_a(int x, int k) {
    auto f = select(1, x, k);
    return f.operator()<2>();
}

int cx_pack_lam_get_b(int x, int k) {
    auto f = select(1, x, k);
    return f.operator()<1>();
}
