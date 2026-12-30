// 准确度->名称绑定与分派->虚分派和静态绑定

namespace {
struct Rule {
    int seed, other;

    Rule(int x, int k) : seed(x), other(k) {
    }

    virtual int read() const {
        return other;
    }

    virtual int add(int n = 1) const {
        return n + other;
    }

    virtual ~Rule() = default;
};

struct Fast final : Rule {
    using Rule::Rule;

    int read() const override {
        return seed;
    }

    int add(int n = 3) const override {
        return seed * n;
    }
};

inline int call_rule(const Rule &r) {
    return r.read();
}

inline int copy_rule(Rule r) {
    return r.read();
}
} // namespace

// 基类引用虚调用与限定基类调用
int cx_virt_ref_a(int x, int k) {
    Fast f{x, k};
    const Rule &r = f;
    return r.Rule::read();
}

int cx_virt_ref_b(int x, int k) {
    Fast f{x, k};
    const Rule &r = f;
    return r.read();
}

// 按值传递发生对象切片
int cx_virt_slice_a(int x, int k) {
    Fast f{x, k};
    return call_rule(f);
}

int cx_virt_slice_b(int x, int k) {
    Fast f{x, k};
    return copy_rule(f);
}

// 动态分派与默认实参按静态类型绑定
int cx_virt_defaults_a(int x, int k) {
    Fast f{x, k};
    const Rule &r = f;
    return f.add() - r.add(3);
}

int cx_virt_defaults_b(int x, int k) {
    Fast f{x, k};
    const Rule &r = f;
    return f.add() - r.add();
}

// 按分支选择多态对象指针
int cx_virt_select_a(int x, int k) {
    Fast f{x, k};
    Rule b{x, k};
    const Rule *p = k ? static_cast<const Rule *>(&f) : &b;
    return p->Rule::read();
}

int cx_virt_select_b(int x, int k) {
    Fast f{x, k};
    Rule b{x, k};
    const Rule *p = k ? static_cast<const Rule *>(&f) : &b;
    return p->read();
}
