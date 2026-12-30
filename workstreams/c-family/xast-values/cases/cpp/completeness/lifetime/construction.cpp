// 完整度->对象生命周期->构造顺序和委托

namespace {
struct Pair {
    int a;
    int b;
};

struct Link {
    int a;
    int b = a + 1;

    explicit Link(int v) : a(v) {
    }

    Link(int u, int v) : Link(u) {
        b = v;
    }
};

struct Base {
    int saved;

    explicit Base(int t) : saved(t) {
    }
};

struct Derived : Base {
    int now;

    Derived(int v, int k) : Base(v), now(k) {
    }
};

struct Bucket {
    Pair nested;
    int z;
};
} // namespace

// 默认成员初始化读取前一个成员
int cx_ctor_default_a(int x, int k) {
    Link o{x};
    o.a = k;
    return o.a;
}

int cx_ctor_default_b(int x, int k) {
    Link o{x};
    o.a = k;
    return o.b;
}

// 委托构造后改写一个成员
int cx_ctor_delegate_a(int x, int k) {
    Link o{x, k};
    return o.b;
}

int cx_ctor_delegate_b(int x, int k) {
    Link o{x, k};
    return o.a;
}

// 派生对象的基类与直接成员初始化
int cx_ctor_base_a(int x, int k) {
    Derived obj{x, k};
    return obj.saved;
}

int cx_ctor_base_b(int x, int k) {
    Derived obj{x, k};
    return obj.now;
}

// C++20 指定初始化与聚合省略成员
int cx_ctor_designate_a(int x, int k) {
    Bucket s{.nested = {x, k}, .z = {}};
    return s.nested.a + s.z;
}

int cx_ctor_designate_b(int x, int k) {
    Bucket s{.nested = {x, k}, .z = {}};
    return s.nested.b + s.z;
}
