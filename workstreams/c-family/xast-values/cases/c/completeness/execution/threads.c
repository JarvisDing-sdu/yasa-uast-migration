// 完整度->求值与系统接口->线程启动与汇合

#include <threads.h>
#include <stdlib.h>
#include <stdatomic.h>
static _Thread_local int stamp;

typedef struct {
    int a, b;
    atomic_int total;
} Job;

static int process(void *p) {
    Job *j = p;
    const int old = stamp;
    stamp = j->a;
    atomic_fetch_add(&j->total, j->a);
    j->b += j->a;
    return old + j->a;
}

static inline int joined(Job *job) {
    thrd_t id;
    int result = 0;
    if (thrd_create(&id, process, job) != thrd_success)
        abort();
    if (thrd_join(id, &result) != thrd_success)
        abort();
    return result;
}

// 新线程写入自己的线程局部量
int ce_joined_local_a(int x, int k) {
    stamp = k;
    Job j = {.a = x, .b = k};
    int worker = joined(&j);
    (void)worker;
    return stamp + worker;
}

int ce_joined_local_b(int x, int k) {
    stamp = k;
    Job j = {.a = x, .b = k};
    int worker = joined(&j);
    (void)worker;
    return stamp;
}

// 启动参数指向副本或原对象
int ce_joined_copy_a(int x, int k) {
    Job j = {.a = x, .b = k};
    Job copy = {.a = j.a, .b = j.b};
    (void)joined(&copy);
    return copy.b;
}

int ce_joined_copy_b(int x, int k) {
    Job j = {.a = x, .b = k};
    Job copy = {.a = j.a, .b = j.b};
    (void)joined(&copy);
    return j.b;
}

// 汇合后观察原子加法和重置之前的值
int ce_joined_total_a(int x, int k) {
    Job j = {.a = x, .b = k, .total = k};
    (void)joined(&j);
    int before = atomic_exchange(&j.total, k);
    (void)before;
    return atomic_load(&j.total);
}

int ce_joined_total_b(int x, int k) {
    Job j = {.a = x, .b = k, .total = k};
    (void)joined(&j);
    int before = atomic_exchange(&j.total, k);
    (void)before;
    return before;
}

// 两个依次完成的线程独立初始化线程局部量
int ce_joined_second_a(int x, int k) {
    Job j = {.a = x, .b = k};
    int first = joined(&j);
    (void)first;
    j.a = k;
    int second = joined(&j);
    return second;
}

int ce_joined_second_b(int x, int k) {
    Job j = {.a = x, .b = k};
    int first = joined(&j);
    (void)first;
    j.a = k;
    int second = joined(&j);
    return first + second;
}
