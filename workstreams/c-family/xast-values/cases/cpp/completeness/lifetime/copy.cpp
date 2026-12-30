// 完整度->对象生命周期->复制构造和复制赋值

namespace {
struct Record {
    int value;
};

struct Clone {
    int a, b;

    Clone(int x, int k) : a(x), b(k) {
    }

    Clone(const Clone &src) : a(src.b), b(src.a) {
    }
};

struct Replace {
    int a, b;

    Replace &operator=(const Replace &src) {
        a = src.a;
        return *this;
    }
};

struct Shallow {
    int *link;
    int snapshot;
};
} // namespace

// 隐式复制构造隔离后续字段写入
int cx_copy_implicit_a(int x, int k) {
    Record first{x};
    [[maybe_unused]] Record second = first;
    first.value = k;
    return second.value;
}

int cx_copy_implicit_b(int x, int k) {
    Record first{x};
    [[maybe_unused]] Record second = first;
    first.value = k;
    return first.value;
}

// 自定义复制构造改变字段对应关系
int cx_copy_reverse_a(int x, int k) {
    Clone src{x, k};
    Clone dst(src);
    return dst.b;
}

int cx_copy_reverse_b(int x, int k) {
    Clone src{x, k};
    Clone dst(src);
    return dst.a;
}

// 自定义复制赋值只复制选定字段
int cx_copy_assign_a(int x, int k) {
    Replace src{x, x}, dst{k, k};
    dst = src;
    return dst.b;
}

int cx_copy_assign_b(int x, int k) {
    Replace src{x, x}, dst{k, k};
    dst = src;
    return dst.a;
}

// 含指针的浅复制保留共享存储
int cx_copy_shallow_a(int x, int k) {
    int v = x;
    Shallow start{&v, v};
    auto next = start;
    *next.link = k;
    return *start.link;
}

int cx_copy_shallow_b(int x, int k) {
    int v = x;
    Shallow start{&v, v};
    auto next = start;
    *next.link = k;
    return start.snapshot;
}
