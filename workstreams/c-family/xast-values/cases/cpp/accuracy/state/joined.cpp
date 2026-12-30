// 准确度->状态与类型->确定汇合的线程对象

#include <thread>
#include <functional>
#include <atomic>

namespace {
[[maybe_unused]] thread_local int current;

void assign(int &dest, int value) {
    dest = value;
}
} // namespace

// 工作线程和调用线程拥有不同的 thread_local 实例
int cx_worker_tls_a(int x, int k) {
    current = k;
    int result = 0;
    {
        std::jthread t([&] {
            current = x;
            result = current;
        });
    }
    return current;
}

int cx_worker_tls_b(int x, int k) {
    current = k;
    int result = 0;
    {
        std::jthread t([&] {
            current = x;
            result = current;
        });
    }
    return current + result;
}

// 引用包装显式指定由哪一个对象接收新值
int cx_worker_ref_a(int x, int k) {
    int a = k, b = k;
    (void)b;
    {
        std::jthread t(assign, std::ref(b), x);
    }
    return a;
}

int cx_worker_ref_b(int x, int k) {
    int a = k, b = k;
    (void)b;
    {
        std::jthread t(assign, std::ref(a), x);
    }
    return a;
}

// 线程对象析构并汇合后再交换原子计数器
int cx_worker_atomic_a(int x, int k) {
    std::atomic<int> n{k};
    {
        std::jthread t([&] { n.fetch_add(x); });
    }
    int before = n.exchange(k);
    (void)before;
    return before;
}

int cx_worker_atomic_b(int x, int k) {
    std::atomic<int> n{k};
    {
        std::jthread t([&] { n.fetch_add(x); });
    }
    int before = n.exchange(k);
    (void)before;
    return n.load();
}

// 线程构造时按值复制与汇合后的独立赋值
int cx_worker_read_a(int x, int k) {
    int r = 0;
    {
        std::jthread t([&r](int v) { r = v; }, x);
    }
    r = k;
    return r;
}

int cx_worker_read_b(int x, int k) {
    int r = 0;
    {
        std::jthread t([&r](int v) { r = v; }, x);
    }
    return r + k;
}
