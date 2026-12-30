// 完整度->运算符与求值->反向候选与比较重写

#include <compare>

namespace {
struct Test {
    int value;

    friend constexpr bool operator==(Test a, int n) {
        return a.value == n;
    }

    constexpr auto operator<=>(int n) const {
        return value <=> n;
    }
};
} // namespace

// 反向候选把左侧整数转换为比较实参
int cx_rewritten_eq_a(int x, int k) {
    Test test{x};
    (void)test;
    return k == test;
}

int cx_rewritten_eq_b(int x, int k) {
    Test test{x};
    (void)test;
    return k == Test{k};
}

// 不等比较复用等号候选再取反
int cx_rewritten_ne_a(int x, int k) {
    Test test{x};
    (void)test;
    return Test{k} != k;
}

int cx_rewritten_ne_b(int x, int k) {
    Test test{x};
    (void)test;
    return test != k;
}

// 小于关系使用反向三路比较结果
int cx_rewritten_less_a(int x, int k) {
    Test test{x};
    (void)test;
    return k < test;
}

int cx_rewritten_less_b(int x, int k) {
    Test test{x};
    (void)test;
    return k < Test{k + 1};
}

// 显式比较类别转换为布尔判断
int cx_rewritten_cat_a(int x, int k) {
    Test t{x};
    auto cmp = (t <=> k);
    (void)cmp;
    return std::is_gt(cmp);
}

int cx_rewritten_cat_b(int x, int k) {
    Test t{x};
    auto cmp = (t <=> k);
    (void)cmp;
    return std::is_lt(Test{k} <=> k);
}
