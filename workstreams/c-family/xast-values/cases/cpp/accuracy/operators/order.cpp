// 准确度->运算符与转换->求值顺序与短路差异

namespace {
struct Flag {
    bool value;
};

inline Flag operator&&(Flag a, Flag b) {
    return {a.value && b.value};
}

inline Flag mark(int &slot, int n) {
    slot = n;
    return {true};
}

struct Token {
    int n;
};

inline int operator,(Token a, Token) {
    return a.n;
}
} // namespace

// 逻辑与的重载形式仍求值右操作数
int cx_order_bool_a(int x, int k) {
    int a = k;
    (void)(Flag{false} && mark(a, x));
    return a;
}

int cx_order_bool_b(int x, int k) {
    int a = k;
    bool flag = false;
    (void)(flag && mark(a, x).value);
    return a;
}

// 重载逗号与内建逗号的结果差异
int cx_order_comma_a(int x, int k) {
    Token a{x}, b{k};
    return (a, b);
}

int cx_order_comma_b(int x, int k) {
    Token a{x}, b{k};
    return ((void)a, b).n;
}

// 条件运算只执行选中的分支
int cx_order_conditional_a(int x, int k) {
    int a = k;
    (void)(k ? (a = x) : k);
    return a;
}

int cx_order_conditional_b(int x, int k) {
    (void)x;
    int a = k;
    (void)(k ? k : (a = k));
    return a;
}

// 赋值先求右侧再求左侧的下标
int cx_order_assign_a(int x, int k) {
    int a[2] = {x, k};
    int i = 0;
    auto next = [&i] { return ++i; };
    a[next()] = a[i];
    return a[1];
}

int cx_order_assign_b(int x, int k) {
    int a[2] = {x, k};
    int i = 0;
    auto next = [&i] { return ++i; };
    a[next()] = a[i];
    return i + k;
}
