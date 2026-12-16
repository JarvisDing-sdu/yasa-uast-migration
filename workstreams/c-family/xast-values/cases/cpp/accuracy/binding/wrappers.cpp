// 准确度->引用与别名->reference_wrapper 和参数绑定

#include <functional>
#include <array>

namespace {
inline void put(int &to, int value) {
    to = value;
}

inline int choose(int first, int second) {
    return 2 * first + second;
}
} // namespace

// 显式 ref 在函数参数上传递写回
int cx_wrap_ref_a(int x, int k) {
    int a = k, b = k;
    put(std::ref(a), x);
    return a + b;
}

int cx_wrap_ref_b(int x, int k) {
    int a = k, b = k;
    put(std::ref(a), x);
    return 2 * b;
}

// 引用包装器赋值会更换目标
int cx_wrap_switch_a(int x, int k) {
    int a = x, b = k;
    auto target = std::ref(a);
    target = std::ref(b);
    return a + target.get();
}

int cx_wrap_switch_b(int x, int k) {
    int a = x, b = k;
    auto target = std::ref(a);
    target = std::ref(b);
    return b + target.get();
}

// bind 对普通值与引用的存储差异
int cx_wrap_bind_a(int x, int k) {
    int a = x;
    [[maybe_unused]] auto f = std::bind(choose, a, std::ref(a));
    a = k;
    return f();
}

int cx_wrap_bind_b(int x, int k) {
    int a = x;
    [[maybe_unused]] auto f = std::bind(choose, a, std::ref(a));
    a = k;
    return choose(a, k);
}

// 引用包装器数组对不同位置写回
int cx_wrap_table_a(int x, int k) {
    int a = k, b = k;
    std::array<std::reference_wrapper<int>, 2> table{a, b};
    table[k].get() = x;
    return table[k].get();
}

int cx_wrap_table_b(int x, int k) {
    int a = k, b = k;
    std::array<std::reference_wrapper<int>, 2> table{a, b};
    table[k].get() = x;
    return table[1 - k].get();
}
