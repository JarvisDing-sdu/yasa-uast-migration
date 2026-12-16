// 完整度->状态与类型->future 结果和延迟调用

#include <future>
#include <functional>

// promise 设置值后 future 取回拷贝
int cx_promise_value_a(int x, int k) {
    std::promise<int> p;
    auto f = p.get_future();
    int v = x;
    p.set_value(v);
    v = k;
    return f.get();
}

int cx_promise_value_b(int x, int k) {
    std::promise<int> p;
    auto f = p.get_future();
    int v = x;
    p.set_value(v);
    v = k;
    return v;
}

// shared_future 的多次读取保持同一结果
int cx_future_shared_a(int x, int k) {
    std::promise<int> p;
    auto f = p.get_future().share();
    p.set_value(x);
    int v = f.get();
    return v + f.get() + k;
}

int cx_future_shared_b(int x, int k) {
    std::promise<int> p;
    auto f = p.get_future().share();
    p.set_value(x);
    int v = f.get();
    return v - f.get() + k;
}

// 延迟执行时分别读取捕获副本和引用
int cx_future_deferred_a(int x, int k) {
    int v = x;
    auto a = std::async(std::launch::deferred, [v] { return v; });
    auto b = std::async(std::launch::deferred, [&v] { return v; });
    v = k;
    return b.get();
}

int cx_future_deferred_b(int x, int k) {
    int v = x;
    auto a = std::async(std::launch::deferred, [v] { return v; });
    auto b = std::async(std::launch::deferred, [&v] { return v; });
    v = k;
    return a.get();
}

// packaged_task 实参与结果渠道
int cx_future_task_a(int x, int k) {
    std::packaged_task<int(int)> f([k](int v) { return v + k; });
    auto q = f.get_future();
    f(x);
    int sum = q.get();
    return sum - x;
}

int cx_future_task_b(int x, int k) {
    std::packaged_task<int(int)> f([k](int v) { return v + k; });
    auto q = f.get_future();
    f(x);
    int sum = q.get();
    return sum;
}
