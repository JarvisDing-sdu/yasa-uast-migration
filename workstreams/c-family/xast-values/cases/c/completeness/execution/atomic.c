// 完整度->求值与系统接口->原子对象成功分支与位操作

#include <stdatomic.h>

// 强比较交换成功时实际存储值与期望副本
int ce_atom_strong_a(int x, int k) {
    atomic_int v;
    atomic_init(&v, k);
    int expected = k;
    atomic_compare_exchange_strong_explicit(&v, &expected, x, memory_order_acq_rel,
                                            memory_order_acquire);
    return expected;
}

int ce_atom_strong_b(int x, int k) {
    atomic_int v;
    atomic_init(&v, k);
    int expected = k;
    atomic_compare_exchange_strong_explicit(&v, &expected, x, memory_order_acq_rel,
                                            memory_order_acquire);
    return atomic_load(&v);
}

// 原子或操作返回修改前的位模式
int ce_atom_bits_a(int x, int k) {
    atomic_uint a;
    atomic_init(&a, (unsigned)k << 3);
    unsigned before = atomic_fetch_or_explicit(&a, (unsigned)x, memory_order_relaxed);
    (void)before;
    return (int)before;
}

int ce_atom_bits_b(int x, int k) {
    atomic_uint a;
    atomic_init(&a, (unsigned)k << 3);
    unsigned before = atomic_fetch_or_explicit(&a, (unsigned)x, memory_order_relaxed);
    (void)before;
    return (int)atomic_load(&a);
}

// 异或原子操作重复后恢复原值
int ce_atom_xor_a(int x, int k) {
    atomic_uint a;
    atomic_init(&a, (unsigned)k);
    atomic_fetch_xor(&a, (unsigned)x);
    unsigned tmp = atomic_fetch_xor(&a, (unsigned)x);
    (void)tmp;
    return (int)tmp;
}

int ce_atom_xor_b(int x, int k) {
    atomic_uint a;
    atomic_init(&a, (unsigned)k);
    atomic_fetch_xor(&a, (unsigned)x);
    unsigned tmp = atomic_fetch_xor(&a, (unsigned)x);
    (void)tmp;
    return (int)atomic_load(&a);
}

// 指针本身的原子交换与所指对象读取
int ce_atom_pointer_a(int x, int k) {
    _Atomic(int *) p;
    atomic_init(&p, &x);
    int *previous = atomic_exchange(&p, &k);
    (void)previous;
    return *atomic_load(&p);
}

int ce_atom_pointer_b(int x, int k) {
    _Atomic(int *) p;
    atomic_init(&p, &x);
    int *previous = atomic_exchange(&p, &k);
    (void)previous;
    return *previous;
}
