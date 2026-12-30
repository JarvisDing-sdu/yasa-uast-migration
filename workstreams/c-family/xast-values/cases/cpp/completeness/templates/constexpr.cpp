// 完整度->模板与泛型->常量求值和未求值操作数

#include <type_traits>

namespace {
consteval int constant(int n) {
    return n + 1;
}

constexpr int choose(int x, int k) {
    return std::is_constant_evaluated() ? k : x;
}

constexpr int scale(int n) {
    return n * 2;
}

inline int change(int &target, int v) noexcept {
    target = v;
    return v;
}
} // namespace

// consteval 结果选择数组索引
int cx_const_eval_a(int x, int k) {
    int a[2] = {k, x};
    return a[constant(0)];
}

int cx_const_eval_b(int x, int k) {
    int a[2] = {k, x};
    return a[constant(-1)];
}

// constexpr 函数在运行时使用实参
int cx_const_runtime_a(int x, int k) {
    return scale(x) + k;
}

int cx_const_runtime_b(int x, int k) {
    (void)x;
    return scale(k);
}

// 运行时分支与显式常量求值的结果隔离
int cx_const_is_a(int x, int k) {
    constexpr int offset = choose(1, 0);
    return choose(x, k) + offset;
}

int cx_const_is_b(int x, int k) {
    constexpr int offset = choose(1, 0);
    return choose(k, x) + offset;
}

// noexcept 和 decltype 内部不执行函数调用
int cx_const_uneval_a(int x, int k) {
    int v = k;
    change(v, x);
    return v;
}

int cx_const_uneval_b(int x, int k) {
    int v = k;
    decltype(change(v, x)) flag = noexcept(change(v, x));
    return v + flag;
}
