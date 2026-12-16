// 准确度->模板与泛型->依赖赋值目标和构造

namespace {
struct Values {
    int a, b;

    int &operator[](int i) {
        return i ? b : a;
    }
};

template <class T> void set_a(T &obj, int v) {
    obj.a = v;
}

template <class T> void set_b(T *p, int v) {
    p->b = v;
}

template <class T> void set_at(T &obj, int i, int v) {
    obj[i] = v;
}

template <class T> T build(int a, int b) {
    return T(a, b);
}

template <class T> void through(T &t, int T::*m, int v) {
    t.*m = v;
}
} // namespace

// 泛型对象按值访问字段并写回
int cx_dep_write_a(int x, int k) {
    Values v{k, k};
    set_a(v, x);
    set_b(&v, k);
    return v.a;
}

int cx_dep_write_b(int x, int k) {
    Values v{k, k};
    set_a(v, x);
    set_b(&v, k);
    return v.b;
}

// 依赖下标产生的引用作为赋值左侧
int cx_dep_ref_a(int x, int k) {
    Values v{k, k};
    set_at(v, k, x);
    return v[1 - k];
}

int cx_dep_ref_b(int x, int k) {
    Values v{k, k};
    set_at(v, k, x);
    return v[k];
}

// 依赖类型以圆括号执行聚合初始化
int cx_dep_ctor_a(int x, int k) {
    auto v = build<Values>(x, k);
    return v.a;
}

int cx_dep_ctor_b(int x, int k) {
    auto v = build<Values>(x, k);
    return v.b;
}

// 模板成员指针写入目标字段
int cx_dep_pointer_a(int x, int k) {
    Values v{k, k};
    through(v, &Values::b, x);
    return v.a;
}

int cx_dep_pointer_b(int x, int k) {
    Values v{k, k};
    through(v, &Values::b, x);
    return v.b;
}
