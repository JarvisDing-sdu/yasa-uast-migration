// 准确度->状态与类型->异常对象与处理顺序

namespace {
struct Failure {
    int n;
};

struct Parent {
    int n;
};

struct Child : Parent {
    int other;
};

inline int maybe_throw(int n, bool enabled) {
    if (enabled)
        throw Failure{n};
    return 0;
}
} // namespace

// 异常对象携带字段的按值传递
int cx_throw_object_a(int x, int k) {
    try {
        throw Failure{x};
    } catch (const Failure &f) {
        return f.n + k;
    }
}

int cx_throw_object_b(int x, int k) {
    (void)x;
    try {
        throw Failure{k};
    } catch (const Failure &f) {
        return f.n;
    }
}

// 跨函数抛出选择 catch 或正常返回
int cx_throw_branch_a(int x, int k) {
    try {
        return maybe_throw(x, k);
    } catch (const Failure &f) {
        return f.n;
    }
}

int cx_throw_branch_b(int x, int k) {
    (void)k;
    try {
        return maybe_throw(x, false);
    } catch (const Failure &f) {
        return f.n;
    }
}

// 派生异常匹配具体处理器或基类引用
int cx_throw_inherit_a(int x, int k) {
    try {
        throw Child{{k}, x};
    } catch (const Child &c) {
        return c.other;
    } catch (const Parent &p) {
        return p.n;
    }
}

int cx_throw_inherit_b(int x, int k) {
    try {
        throw Child{{k}, x};
    } catch (const Parent &p) {
        return p.n;
    }
}

// 重抛原对象与抛出新异常对象
int cx_throw_rethrow_a(int x, int k) {
    try {
        try {
            throw Failure{x};
        } catch (const Failure &) {
            throw;
        }
    } catch (const Failure &f) {
        return f.n + k;
    }
}

int cx_throw_rethrow_b(int x, int k) {
    try {
        try {
            throw Failure{x};
        } catch (const Failure &) {
            throw Failure{k};
        }
    } catch (const Failure &f) {
        return f.n;
    }
}
