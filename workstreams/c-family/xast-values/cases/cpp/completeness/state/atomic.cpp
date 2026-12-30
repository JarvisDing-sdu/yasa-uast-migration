// 完整度->状态与类型->单线程原子对象的值语义

#include <atomic>

// exchange 的返回值和最终存储值
int cx_atomic_exchange_a(int x, int k) {
    std::atomic<int> a{x};
    [[maybe_unused]] int old = a.exchange(k, std::memory_order_relaxed);
    return a.load();
}

int cx_atomic_exchange_b(int x, int k) {
    std::atomic<int> a{x};
    [[maybe_unused]] int old = a.exchange(k, std::memory_order_relaxed);
    return old;
}

// fetch_add 先返回旧值再修改
int cx_atomic_fetch_a(int x, int k) {
    std::atomic<int> a{k};
    [[maybe_unused]] int old = a.fetch_add(x);
    return old;
}

int cx_atomic_fetch_b(int x, int k) {
    std::atomic<int> a{k};
    [[maybe_unused]] int old = a.fetch_add(x);
    return a.load();
}

// 比较交换失败后写回 expected 值
int cx_atomic_compare_a(int x, int k) {
    std::atomic<int> v{x};
    int expected = 7;
    [[maybe_unused]] bool ok = v.compare_exchange_strong(expected, k);
    return int(ok);
}

int cx_atomic_compare_b(int x, int k) {
    std::atomic<int> v{x};
    int expected = 7;
    [[maybe_unused]] bool ok = v.compare_exchange_strong(expected, k);
    return expected;
}

// atomic_ref 写回原有的对齐存储
int cx_atomic_reference_a(int x, int k) {
    alignas(std::atomic_ref<int>::required_alignment) int v = k;
    [[maybe_unused]] int before = v;
    {
        std::atomic_ref<int> a(v);
        a.store(x);
    }
    return v;
}

int cx_atomic_reference_b(int x, int k) {
    alignas(std::atomic_ref<int>::required_alignment) int v = k;
    [[maybe_unused]] int before = v;
    {
        std::atomic_ref<int> a(v);
        a.store(x);
    }
    return before;
}
