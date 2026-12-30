// 准确度->闭包与回调->值捕获和引用捕获

// 按值捕获后外部变量被覆盖
int cx_lambda_byval_a(int x, int k) {
    int a = x;
    [[maybe_unused]] auto snapshot = [a] { return a; };
    a = k;
    return a + k;
}

int cx_lambda_byval_b(int x, int k) {
    int a = x;
    [[maybe_unused]] auto snapshot = [a] { return a; };
    a = k;
    return snapshot() + a;
}

// 引用捕获跟随原变量写入
int cx_lambda_byref_a(int x, int k) {
    int a = k;
    [[maybe_unused]] auto live = [&a] { return a; };
    [[maybe_unused]] auto saved = [a] { return a; };
    a = x;
    return saved();
}

int cx_lambda_byref_b(int x, int k) {
    int a = k;
    [[maybe_unused]] auto live = [&a] { return a; };
    [[maybe_unused]] auto saved = [a] { return a; };
    a = x;
    return live();
}

// 同一闭包内同时使用值捕获与引用捕获
int cx_lambda_mixed_a(int x, int k) {
    int a = x, b = x;
    auto get = [=, &b](bool left) { return left ? a : b; };
    a = k;
    b = k;
    return get(false) + a;
}

int cx_lambda_mixed_b(int x, int k) {
    int a = x, b = x;
    auto get = [=, &b](bool left) { return left ? a : b; };
    a = k;
    b = k;
    return get(true) + a;
}

// 初始化捕获表达式在创建时求值
int cx_lambda_init_a(int x, int k) {
    int n = x;
    [[maybe_unused]] auto f = [v = n + k] { return v; };
    n = k;
    return f() + n;
}

int cx_lambda_init_b(int x, int k) {
    int n = x;
    [[maybe_unused]] auto f = [v = n + k] { return v; };
    n = k;
    return n + k;
}
