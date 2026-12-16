// 准确度->闭包与回调->可变闭包和状态复制

#include <memory>
#include <utility>

// mutable 修改副本不写回原变量
int cx_lambda_mutable_a(int x, int k) {
    int a = k;
    auto set = [a](int v) mutable {
        a = v;
        return a;
    };
    [[maybe_unused]] int z = set(x);
    return a;
}

int cx_lambda_mutable_b(int x, int k) {
    int a = k;
    auto set = [a](int v) mutable {
        a = v;
        return a;
    };
    [[maybe_unused]] int z = set(x);
    return z;
}

// 闭包拷贝隔离累计状态
int cx_lambda_copy_a(int x, int k) {
    auto f = [v = k](int n) mutable {
        v += n;
        return v;
    };
    [[maybe_unused]] auto g = f;
    f(x);
    return f(0);
}

int cx_lambda_copy_b(int x, int k) {
    auto f = [v = k](int n) mutable {
        v += n;
        return v;
    };
    [[maybe_unused]] auto g = f;
    f(x);
    return g(0);
}

// 移动捕获独占资源
int cx_lambda_move_a(int x, int k) {
    auto p = std::make_unique<int>(x);
    auto f = [q = std::move(p)] { return *q; };
    return p ? *p : k;
}

int cx_lambda_move_b(int x, int k) {
    auto p = std::make_unique<int>(x);
    auto f = [q = std::move(p)] { return *q; };
    return f() + k;
}

// 嵌套闭包保存不同时间点的值
int cx_lambda_nested_a(int x, int k) {
    int a = x;
    auto factory = [&a] { return [v = a] { return v; }; };
    [[maybe_unused]] auto before = factory();
    a = k;
    [[maybe_unused]] auto after = factory();
    return after();
}

int cx_lambda_nested_b(int x, int k) {
    int a = x;
    auto factory = [&a] { return [v = a] { return v; }; };
    [[maybe_unused]] auto before = factory();
    a = k;
    [[maybe_unused]] auto after = factory();
    return before();
}
