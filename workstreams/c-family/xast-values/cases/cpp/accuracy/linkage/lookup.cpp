// 准确度->跨文件与预处理->命名空间隔离和局部遮蔽

namespace {
namespace red {
inline int value(int a, int) {
    return a;
}

[[maybe_unused]] inline int n = 0;
} // namespace red

namespace blue {
inline int value(int, int b) {
    return b;
}

[[maybe_unused]] inline int n = 0;
} // namespace blue
namespace alias = red;

struct Holder {
    int field;

    int read(int field) const {
        return field;
    }

    int member(int field) const {
        (void)field;
        return this->field;
    }
};
} // namespace

// 命名空间别名解析同名函数
int cx_scope_names_a(int x, int k) {
    return blue::value(x, k);
}

int cx_scope_names_b(int x, int k) {
    return alias::value(x, k);
}

// 不同命名空间的同名内联变量
int cx_scope_global_a(int x, int k) {
    red::n = x;
    blue::n = k;
    return alias::n;
}

int cx_scope_global_b(int x, int k) {
    red::n = x;
    blue::n = k;
    return blue::n;
}

// 形参遮蔽成员时显式 this 区分
int cx_scope_this_a(int x, int k) {
    Holder h{x};
    return h.member(k);
}

int cx_scope_this_b(int x, int k) {
    Holder h{x};
    return h.read(k);
}

// if 初始化语句中的局部名称遮蔽
int cx_scope_init_a(int x, int k) {
    int v = k;
    if (int v = x; v > 0)
        return v;
    return v;
}

int cx_scope_init_b(int x, int k) {
    int v = k;
    if (int v = x; v > 0) {
        (void)v;
    }
    return v;
}
