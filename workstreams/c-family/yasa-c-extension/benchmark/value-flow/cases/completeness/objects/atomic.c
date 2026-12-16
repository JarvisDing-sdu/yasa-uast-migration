// 完整度->对象表示->单线程原子对象

#include <stdatomic.h>

// 对一个原子对象的更新不影响另一个对象
int atomic_store_a(int x, int k) {
    _Atomic int a, b;
    atomic_init(&a, k);
    atomic_init(&b, k);
    atomic_store_explicit(&a, x, memory_order_relaxed);
    return atomic_load(&b);
}

int atomic_store_b(int x, int k) {
    _Atomic int a, b;
    atomic_init(&a, k);
    atomic_init(&b, k);
    atomic_store_explicit(&a, x, memory_order_relaxed);
    return atomic_load(&a);
}

// 原子交换返回旧值
int atomic_exchange_a(int x, int k) {
    atomic_int a;
    atomic_init(&a, x);
    int old = atomic_exchange(&a, k);
    (void)old;
    return old;
}

int atomic_exchange_b(int x, int k) {
    atomic_int a;
    atomic_init(&a, x);
    int old = atomic_exchange(&a, k);
    (void)old;
    return atomic_load(&a);
}

// 原子累加前的值和更新后的值
int atomic_add_a(int x, int k) {
    atomic_int a;
    atomic_init(&a, k);
    int old = atomic_fetch_add(&a, x);
    (void)old;
    return old;
}

int atomic_add_b(int x, int k) {
    atomic_int a;
    atomic_init(&a, k);
    int old = atomic_fetch_add(&a, x);
    (void)old;
    return atomic_load(&a);
}

// 强比较交换失败时更新期望参数
int atomic_compare_a(int x, int k) {
    atomic_int a;
    atomic_init(&a, x);
    int expected = 9;
    int ok = atomic_compare_exchange_strong(&a, &expected, k);
    (void)ok;
    return expected;
}

int atomic_compare_b(int x, int k) {
    atomic_int a;
    atomic_init(&a, x);
    int expected = 9;
    int ok = atomic_compare_exchange_strong(&a, &expected, k);
    (void)ok;
    return ok;
}
