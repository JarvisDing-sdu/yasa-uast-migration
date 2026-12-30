// 完整度->跨文件与预处理->特殊成员和定制点

#include <utility>
#include <algorithm>
#include <initializer_list>

namespace {
struct Duo {
    int a, b;

    friend void swap(Duo &x, Duo &y) noexcept {
        std::swap(x.a, y.a);
    }
};

struct Values {
    int n;

    Values(int, int b) : n(b) {
    }

    Values(std::initializer_list<int> values) : n(*values.begin()) {
    }
};

struct Entry {
    int x;
};

inline Entry operator""_shift(unsigned long long v) {
    return {int(v) + 1};
}
} // namespace

// 未限定 swap 通过 ADL 找到仅交换一个成员的友元
int cx_custom_swap_a(int x, int k) {
    Duo a{x, x}, b{k, k};
    using std::swap;
    swap(a, b);
    return a.a;
}

int cx_custom_swap_b(int x, int k) {
    Duo a{x, x}, b{k, k};
    using std::swap;
    swap(a, b);
    return a.b;
}

// ranges swap 定制点选择对象的友元
int cx_custom_ranges_a(int x, int k) {
    Duo a{x, x}, b{k, k};
    std::ranges::swap(a, b);
    return b.a;
}

int cx_custom_ranges_b(int x, int k) {
    Duo a{x, x}, b{k, k};
    std::ranges::swap(a, b);
    return b.b;
}

// 列表初始化优先选择 initializer_list 重载
int cx_custom_list_a(int x, int k) {
    Values a{x, k};
    Values b(x, k);
    return b.n;
}

int cx_custom_list_b(int x, int k) {
    Values a{x, k};
    Values b(x, k);
    return a.n;
}

// 用户定义字面量参与下标计算
int cx_custom_literal_a(int x, int k) {
    int values[] = {k, x};
    return values[(0_shift).x - 1];
}

int cx_custom_literal_b(int x, int k) {
    int values[] = {k, x};
    return values[(0_shift).x];
}
