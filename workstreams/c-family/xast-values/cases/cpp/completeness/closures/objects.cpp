// 完整度->闭包与回调->捕获对象和泛型闭包

namespace {
struct Counter {
    int n;

    auto live() {
        return [this] { return n; };
    }

    auto saved() {
        return [*this] { return n; };
    }

    auto both(int k) {
        return [this, k](bool select) { return select ? n : k; };
    }
};
} // namespace

// this 与星号 this 捕获对对象修改的可见性
int cx_lambda_this_a(int x, int k) {
    Counter c{x};
    [[maybe_unused]] auto f = c.live();
    [[maybe_unused]] auto g = c.saved();
    c.n = k;
    return f();
}

int cx_lambda_this_b(int x, int k) {
    Counter c{x};
    [[maybe_unused]] auto f = c.live();
    [[maybe_unused]] auto g = c.saved();
    c.n = k;
    return g();
}

// 闭包同时引用成员与按值捕获形参
int cx_lambda_object_a(int x, int k) {
    Counter c{k};
    auto f = c.both(k);
    c.n = x;
    return f(true);
}

int cx_lambda_object_b(int x, int k) {
    Counter c{k};
    auto f = c.both(k);
    c.n = x;
    return f(false);
}

// 泛型 lambda 推导引用参数并交换值
int cx_lambda_generic_a(int x, int k) {
    auto f = [](auto &a, auto b) {
        auto old = a;
        a = b;
        return old;
    };
    int v = x;
    [[maybe_unused]] int prior = f(v, k);
    return prior;
}

int cx_lambda_generic_b(int x, int k) {
    auto f = [](auto &a, auto b) {
        auto old = a;
        a = b;
        return old;
    };
    int v = x;
    [[maybe_unused]] int prior = f(v, k);
    return v;
}

// 模板 lambda 显式选择非类型实参
int cx_lambda_template_a(int x, int k) {
    auto at = []<int I>(int a, int b) {
        if constexpr (I == 0)
            return a;
        else
            return b;
    };
    return at.operator()<1>(x, k);
}

int cx_lambda_template_b(int x, int k) {
    auto at = []<int I>(int a, int b) {
        if constexpr (I == 0)
            return a;
        else
            return b;
    };
    return at.operator()<0>(x, k);
}
