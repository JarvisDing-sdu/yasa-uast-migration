// 完整度->状态与类型->协程返回值与自定义等待器

#include <coroutine>
#include <exception>

namespace {
struct Offset {
    int value;

    bool await_ready() const noexcept {
        return true;
    }

    void await_suspend(std::coroutine_handle<>) const noexcept {
    }

    int await_resume() const noexcept {
        return value + 1;
    }
};

struct Result {
    struct promise_type;
    using Handle = std::coroutine_handle<promise_type>;

    struct promise_type {
        int value = 0;
        promise_type() noexcept = default;

        Handle get_return_object() noexcept {
            return Handle::from_promise(*this);
        }

        std::suspend_never initial_suspend() const noexcept {
            return {};
        }

        std::suspend_always final_suspend() const noexcept {
            return {};
        }

        void return_value(int v) noexcept {
            value = v;
        }

        void unhandled_exception() const noexcept {
            std::terminate();
        }
    };

    Handle h;

    Result(Handle t) noexcept : h(t) {
    }

    Result(Result const &) = delete;
    Result &operator=(Result const &) = delete;

    ~Result() {
        h.destroy();
    }

    int read() const noexcept {
        return h.promise().value;
    }

    void advance() {
        if (!h.done())
            h.resume();
    }
};

inline Result add(int a, int b) {
    int v = co_await Offset{a};
    co_return v + b;
}

inline Result pause(int &a) {
    int n = a;
    co_await std::suspend_always{};
    co_return a + n;
}

inline Result eager(int a) {
    co_return a;
}
} // namespace

// 自定义等待器直接返回计算值
int cx_await_ready_a(int x, int k) {
    (void)x;
    return add(k, k).read();
}

int cx_await_ready_b(int x, int k) {
    return add(x, k).read();
}

// 保存挂起前的副本并在恢复时读取引用
int cx_await_paused_a(int x, int k) {
    int n = x;
    auto result = pause(n);
    int before = result.read();
    (void)before;
    n = k;
    result.advance();
    return before + n;
}

int cx_await_paused_b(int x, int k) {
    int n = x;
    auto result = pause(n);
    int before = result.read();
    (void)before;
    n = k;
    result.advance();
    return before + result.read();
}

// 立即启动的协程通过 promise 传递返回值
int cx_await_return_a(int x, int k) {
    (void)x;
    return eager(k).read();
}

int cx_await_return_b(int x, int k) {
    (void)k;
    return eager(x).read();
}

// 上一次协程的同步结果作为下一次调用的参数
int cx_await_nested_a(int x, int k) {
    auto next = add(x, k);
    auto last = eager(next.read());
    return last.read();
}

int cx_await_nested_b(int x, int k) {
    auto next = add(x, k);
    auto last = eager(next.read());
    return eager(k).read();
}
