// 准确度->组合场景->事件订阅与延迟回调

#include <functional>
#include <vector>

namespace {
struct Listeners {
    std::vector<std::function<void(int)>> slots;

    void fire(int v) {
        for (auto &f : slots)
            if (f)
                f(v);
    }
};
} // namespace

// 多个监听器写入独立的状态
int cx_event_targets_a(int x, int k) {
    int a = 0, b = 0;
    Listeners bus;
    bus.slots.push_back([&a](int v) { a = v; });
    bus.slots.push_back([&b, k](int) { b = k; });
    bus.fire(x);
    return a;
}

int cx_event_targets_b(int x, int k) {
    int a = 0, b = 0;
    Listeners bus;
    bus.slots.push_back([&a](int v) { a = v; });
    bus.slots.push_back([&b, k](int) { b = k; });
    bus.fire(x);
    return b;
}

// 移除监听后不会触发被删除的回调
int cx_event_clear_a(int x, int k) {
    int a = k, b = k;
    Listeners l;
    l.slots.push_back([&a](int v) { a = v; });
    l.slots.push_back([&b](int v) { b = v; });
    l.slots.pop_back();
    l.fire(x);
    return a;
}

int cx_event_clear_b(int x, int k) {
    int a = k, b = k;
    Listeners l;
    l.slots.push_back([&a](int v) { a = v; });
    l.slots.push_back([&b](int v) { b = v; });
    l.slots.pop_back();
    l.fire(x);
    return b;
}

// 延迟调用持有快照或现场引用
int cx_event_defer_a(int x, int k) {
    int prior = k, now = k, v = x;
    Listeners l;
    l.slots.push_back([v, &prior](int) { prior = v; });
    l.slots.push_back([&](int) { now = v; });
    v = k;
    l.fire(0);
    return now;
}

int cx_event_defer_b(int x, int k) {
    int prior = k, now = k, v = x;
    Listeners l;
    l.slots.push_back([v, &prior](int) { prior = v; });
    l.slots.push_back([&](int) { now = v; });
    v = k;
    l.fire(0);
    return prior;
}

// 同一数值在通知前后的状态
int cx_event_phase_a(int x, int k) {
    int n = k;
    Listeners l;
    l.slots.push_back([&n](int v) { n += v; });
    [[maybe_unused]] int old = n;
    l.fire(x);
    return old;
}

int cx_event_phase_b(int x, int k) {
    int n = k;
    Listeners l;
    l.slots.push_back([&n](int v) { n += v; });
    [[maybe_unused]] int old = n;
    l.fire(x);
    return n;
}
