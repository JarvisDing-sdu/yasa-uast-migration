// 完整度->状态与类型->协程挂起与恢复

#include <coroutine>
#include <exception>
#include <utility>

namespace {
struct Values {
    struct promise_type;
    using Handle = std::coroutine_handle<promise_type>;

    struct promise_type {
        promise_type() noexcept = default;
        int current = 0;

        Handle get_return_object() noexcept {
            return Handle::from_promise(*this);
        }

        std::suspend_always initial_suspend() noexcept {
            return {};
        }

        std::suspend_always final_suspend() noexcept {
            return {};
        }

        std::suspend_always yield_value(int v) noexcept {
            current = v;
            return {};
        }

        void return_void() noexcept {
        }

        void unhandled_exception() noexcept {
            std::terminate();
        }
    };

    Handle h;

    Values(Handle token) noexcept : h(token) {
    }

    Values(Values const &) = delete;

    Values(Values &&v) noexcept : h(std::exchange(v.h, {})) {
    }

    ~Values() {
        if (h)
            h.destroy();
    }

    int step() {
        if (!h.done())
            h.resume();
        return h.promise().current;
    }
};

inline Values sequence(int a, int b) {
    co_yield a;
    co_yield b;
}

inline Values observe(int &a, int b) {
    co_yield a;
    co_yield b;
    co_yield a;
}

inline Values delay(int n) {
    co_await std::suspend_always{};
    co_yield n;
}
} // namespace

// 生成器恢复次数决定当前产出
int cx_coro_yield_a(int x, int k) {
    auto g = sequence(x, k);
    [[maybe_unused]] int first = g.step();
    [[maybe_unused]] int second = g.step();
    return first;
}

int cx_coro_yield_b(int x, int k) {
    auto g = sequence(x, k);
    [[maybe_unused]] int first = g.step();
    [[maybe_unused]] int second = g.step();
    return second;
}

// 协程按值形参存储在协程帧中
int cx_coro_args_a(int x, int k) {
    int v = x;
    auto g = sequence(v, k);
    v = k;
    return v;
}

int cx_coro_args_b(int x, int k) {
    int v = x;
    auto g = sequence(v, k);
    v = k;
    return g.step();
}

// 挂起后按引用访问仍存活的外部对象
int cx_coro_refs_a(int x, int k) {
    int v = x;
    auto g = observe(v, k);
    [[maybe_unused]] int prior = g.step();
    v = k;
    (void)g.step();
    [[maybe_unused]] int next = g.step();
    return prior;
}

int cx_coro_refs_b(int x, int k) {
    int v = x;
    auto g = observe(v, k);
    [[maybe_unused]] int prior = g.step();
    v = k;
    (void)g.step();
    [[maybe_unused]] int next = g.step();
    return next;
}

// co_await 先挂起再进入 co_yield
int cx_coro_wait_a(int x, int k) {
    auto g = delay(x);
    [[maybe_unused]] int paused = g.step();
    [[maybe_unused]] int ready = g.step();
    return ready + k;
}

int cx_coro_wait_b(int x, int k) {
    auto g = delay(x);
    [[maybe_unused]] int paused = g.step();
    [[maybe_unused]] int ready = g.step();
    return paused + k;
}
