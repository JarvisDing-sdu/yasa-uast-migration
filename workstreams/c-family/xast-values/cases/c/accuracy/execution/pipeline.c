// 准确度->求值与系统接口->多阶段数值流水线

#include "c_api.h"

typedef struct {
    vf_point state;
    int sum;
} Pipeline;

static inline void add(Pipeline *p, int sample) {
    p->sum += sample;
    p->state.first = p->state.second;
    p->state.second = sample;
}

static inline void emit(Pipeline p, int *recent, int *older) {
    vf_split(p.state.second, p.state.first, recent, older);
}

// 两次更新后跨文件输出新旧值
int ce_pipe_order_a(int x, int k) {
    Pipeline p = {0};
    add(&p, x);
    add(&p, k);
    int new_value = 0, old = 0;
    emit(p, &new_value, &old);
    return old;
}

int ce_pipe_order_b(int x, int k) {
    Pipeline p = {0};
    add(&p, x);
    add(&p, k);
    int new_value = 0, old = 0;
    emit(p, &new_value, &old);
    return new_value;
}

// 早期样本移出窗口后仍影响累加值
int ce_pipe_shift_a(int x, int k) {
    Pipeline p = {0};
    add(&p, x);
    add(&p, k);
    add(&p, 1);
    return p.state.first;
}

int ce_pipe_shift_b(int x, int k) {
    Pipeline p = {0};
    add(&p, x);
    add(&p, k);
    add(&p, 1);
    return p.sum;
}

// 流水线分支以值拷贝保留独立状态
int ce_pipe_copy_a(int x, int k) {
    Pipeline a = {0};
    add(&a, k);
    Pipeline b = a;
    add(&b, x);
    return b.sum;
}

int ce_pipe_copy_b(int x, int k) {
    Pipeline a = {0};
    add(&a, k);
    Pipeline b = a;
    add(&b, x);
    return a.sum;
}

// 复合字面量重置后旧值只保留在快照中
int ce_pipe_reset_a(int x, int k) {
    Pipeline a = {0};
    add(&a, x);
    int old = a.sum;
    (void)old;
    a = (Pipeline){0};
    add(&a, k);
    return a.sum + old;
}

int ce_pipe_reset_b(int x, int k) {
    Pipeline a = {0};
    add(&a, x);
    int old = a.sum;
    (void)old;
    a = (Pipeline){0};
    add(&a, k);
    return a.sum;
}
