// 完整度->运算符与转换->重载算术和自增

namespace {
struct Number {
    int v;

    Number operator+(Number rhs) const {
        return {2 * v + rhs.v};
    }

    Number &operator+=(Number rhs) {
        v = rhs.v;
        return *this;
    }

    Number &operator++() {
        ++v;
        return *this;
    }

    Number operator++(int) {
        auto old = *this;
        ++v;
        return old;
    }

    friend Number operator-(Number a, Number b) {
        return {a.v - b.v};
    }
};
} // namespace

// 成员加号和隐藏友元组合
int cx_op_sum_a(int x, int k) {
    Number a{x}, b{k};
    return ((a + b) - (a + a)).v + x;
}

int cx_op_sum_b(int x, int k) {
    Number a{x}, b{k};
    return ((a + b) - a).v;
}

// 复合赋值运算符自定义写回
int cx_op_assign_a(int x, int k) {
    Number a{x}, b{k};
    [[maybe_unused]] auto saved = a;
    a += b;
    return saved.v + a.v;
}

int cx_op_assign_b(int x, int k) {
    Number a{x}, b{k};
    [[maybe_unused]] auto saved = a;
    a += b;
    return a.v + b.v;
}

// 前置自增返回原对象引用
int cx_op_prefix_a(int x, int k) {
    Number a{x};
    Number &b = ++a;
    [[maybe_unused]] int old = b.v;
    a.v = k;
    return old;
}

int cx_op_prefix_b(int x, int k) {
    Number a{x};
    Number &b = ++a;
    [[maybe_unused]] int old = b.v;
    a.v = k;
    return b.v;
}

// 后置自增返回更新前的对象
int cx_op_postfix_a(int x, int k) {
    Number a{x};
    [[maybe_unused]] Number prev = a++;
    a.v = k;
    return a.v;
}

int cx_op_postfix_b(int x, int k) {
    Number a{x};
    [[maybe_unused]] Number prev = a++;
    a.v = k;
    return prev.v;
}
