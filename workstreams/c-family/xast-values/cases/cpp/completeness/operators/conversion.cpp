// 完整度->运算符与转换->用户定义转换和比较

#include <compare>

namespace {
struct Number {
    int v;

    explicit operator bool() const {
        return v > 1;
    }

    operator int() const {
        return v + 1;
    }
};

struct Pair {
    int a, b;
    auto operator<=>(const Pair &) const = default;
};

struct Box {
    int value;

    Box(int n) : value(n + 4) {
    }
};

inline int read(Box b) {
    return b.value;
}
} // namespace

// 条件上下文选择显式布尔转换
int cx_conv_context_a(int x, int k) {
    Number n{x};
    return n ? k + 1 : k;
}

int cx_conv_context_b(int x, int k) {
    Number n{x};
    return n ? k : k;
}

// 隐式整型转换与封装值之间的差
int cx_conv_int_a(int x, int k) {
    Number v{x};
    int a = v;
    return a - v.v + k;
}

int cx_conv_int_b(int x, int k) {
    Number v{x};
    int a = v;
    return a + k;
}

// 非 explicit 构造作为实参转换
int cx_conv_ctor_a(int x, int k) {
    (void)x;
    return read(k) + k;
}

int cx_conv_ctor_b(int x, int k) {
    return read(x) + k;
}

// 三路比较生成关系运算符
int cx_conv_spaceship_a(int x, int k) {
    [[maybe_unused]] Pair a{k, x}, b{k, 1}, c{k, x};
    return a != c;
}

int cx_conv_spaceship_b(int x, int k) {
    [[maybe_unused]] Pair a{k, x}, b{k, 1}, c{k, x};
    return a < b;
}
