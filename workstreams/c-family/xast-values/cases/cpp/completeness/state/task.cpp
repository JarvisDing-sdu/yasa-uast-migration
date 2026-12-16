// 完整度->状态与类型->可移动任务和共享结果

#include <future>
#include <utility>

namespace {
int first_arg(int a, int) {
    return a;
}

int last_arg(int, int b) {
    return b;
}
} // namespace

// 打包任务按绑定的函数签名选取值
int cx_task_fn_a(int x, int k) {
    std::packaged_task<int(int, int)> t(first_arg);
    auto f = t.get_future();
    t(x, k);
    return f.get();
}

int cx_task_fn_b(int x, int k) {
    std::packaged_task<int(int, int)> t(last_arg);
    auto f = t.get_future();
    t(x, k);
    return f.get();
}

// 任务移动后由接收者履约
int cx_task_move_a(int x, int k) {
    std::packaged_task<int(int, int)> t(first_arg);
    auto f = t.get_future();
    auto other = std::move(t);
    other(k, x);
    return f.get();
}

int cx_task_move_b(int x, int k) {
    std::packaged_task<int(int, int)> t(first_arg);
    auto f = t.get_future();
    auto other = std::move(t);
    other(x, k);
    return f.get();
}

// 共享结果允许在原值改变后重复读取
int cx_task_shared_a(int x, int k) {
    std::promise<int> p;
    auto f = p.get_future().share();
    auto copy = f;
    p.set_value(x);
    x = k;
    return copy.get() + f.get();
}

int cx_task_shared_b(int x, int k) {
    std::promise<int> p;
    auto f = p.get_future().share();
    auto copy = f;
    p.set_value(x);
    x = k;
    return x + k;
}

// 任务重置前后各有独立的共享状态
int cx_task_reset_a(int x, int k) {
    std::packaged_task<int(int, int)> t(first_arg);
    auto f = t.get_future();
    t(x, k);
    t.reset();
    auto g = t.get_future();
    t(k, x);
    return f.get() + g.get();
}

int cx_task_reset_b(int x, int k) {
    std::packaged_task<int(int, int)> t(first_arg);
    auto f = t.get_future();
    t(x, k);
    t.reset();
    auto g = t.get_future();
    t(k, x);
    return g.get();
}
