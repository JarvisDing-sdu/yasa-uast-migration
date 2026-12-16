// 准确度->路径敏感->非局部跳转

#include <setjmp.h>

static inline void resume_at(jmp_buf env, int n) {
    longjmp(env, n);
}

// longjmp 返回非零分支中的值选择
int jump_result_a(int x, int k) {
    jmp_buf target;
    if (setjmp(target) == 0)
        resume_at(target, x + 1);
    return k;
}

int jump_result_b(int x, int k) {
    jmp_buf target;
    if (setjmp(target) == 0)
        resume_at(target, k + 1);
    return x;
}

// 跳转前修改的 volatile 局部量
int jump_state_a(int x, int k) {
    jmp_buf target;
    volatile int y = k;
    if (setjmp(target) == 0) {
        y = x;
        resume_at(target, 1);
    }
    return y;
}

int jump_state_b(int x, int k) {
    jmp_buf target;
    volatile int y = x;
    if (setjmp(target) == 0) {
        y = k;
        resume_at(target, 1);
    }
    return y;
}

// longjmp 的零参数按一返回
int jump_zero_a(int x, int k) {
    jmp_buf target;
    if (setjmp(target) == 1)
        return k;
    resume_at(target, x % 2);
    return x;
}

int jump_zero_b(int x, int k) {
    jmp_buf target;
    if (setjmp(target) == 1)
        return x;
    resume_at(target, k);
    return k;
}

// 第二次返回值决定进入的分支
int jump_branch_a(int x, int k) {
    jmp_buf target;
    switch (setjmp(target)) {
    case 0:
        longjmp(target, x + 1);
    case 1:
        return k;
    default:
        return k + 1;
    }
}

int jump_branch_b(int x, int k) {
    jmp_buf target;
    switch (setjmp(target)) {
    case 0:
        longjmp(target, x + 1);
    case 1:
        return k;
    default:
        return k;
    }
}
