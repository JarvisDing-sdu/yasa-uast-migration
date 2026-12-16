// 完整度->模板与泛型->依赖类型的可写目标

namespace {
struct Grid {
    int items[2];

    int &operator[](int i) {
        return items[i];
    }

    int &operator()(int i) {
        return items[i];
    }

    int &operator*() {
        return items[0];
    }
};

template <class T> void put(T &t, int v) {
    t[0] = v;
}

template <class T> void add(T &t, int v) {
    t(1) += v;
}

template <class T> void write_ref(T &t, int v) {
    *t = v;
}

template <class T> void bycopy(T t, int v) {
    t[0] = v;
}
} // namespace

// 下标操作符在模板实例化后返回引用
int cx_tgt_bracket_a(int x, int k) {
    Grid g{{k, k}};
    put(g, x);
    return g[0];
}

int cx_tgt_bracket_b(int x, int k) {
    Grid g{{k, k}};
    put(g, x);
    return g[1];
}

// 依赖函数对象通过引用返回值复合赋值
int cx_tgt_call_a(int x, int k) {
    Grid g{{k, k}};
    add(g, x);
    return g(1);
}

int cx_tgt_call_b(int x, int k) {
    Grid g{{k, k}};
    add(g, x);
    return g(0);
}

// 重载解引用作为模板赋值左操作数
int cx_tgt_star_a(int x, int k) {
    Grid g{{k, k}};
    write_ref(g, x);
    return g[1];
}

int cx_tgt_star_b(int x, int k) {
    Grid g{{k, k}};
    write_ref(g, x);
    return *g;
}

// 模板对值形参与引用形参的依赖写入
int cx_tgt_copy_a(int x, int k) {
    Grid g{{k, k}};
    put(g, x);
    return g[0] + g[1];
}

int cx_tgt_copy_b(int x, int k) {
    Grid g{{k, k}};
    bycopy(g, x);
    return g[0] + g[1];
}
