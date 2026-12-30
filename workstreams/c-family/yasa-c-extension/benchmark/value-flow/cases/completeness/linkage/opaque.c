// 完整度->编译单元->不透明结构体接口

#include "shared.h"

// 只见前向声明的客户端读取不同属性
int opaque_read_a(int x, int k) {
    VFState *s = vf_begin(k);
    vf_push(s, x);
    return vf_total(s);
}

int opaque_read_b(int x, int k) {
    VFState *s = vf_begin(k);
    vf_push(s, x);
    return vf_steps(s);
}

// 在隐藏实现中清空状态
int opaque_reset_a(int x, int k) {
    VFState *s = vf_begin(x);
    int before = vf_total(s);
    vf_clear(s);
    vf_push(s, k);
    (void)before;
    return vf_total(s);
}

int opaque_reset_b(int x, int k) {
    VFState *s = vf_begin(x);
    int before = vf_total(s);
    vf_clear(s);
    vf_push(s, k);
    (void)before;
    return before;
}

// 重复获取同一个内部对象的句柄
int opaque_handle_a(int x, int k) {
    VFState *a = vf_begin(k);
    VFState *b = vf_begin(0);
    vf_push(b, x);
    return vf_total(a);
}

int opaque_handle_b(int x, int k) {
    VFState *a = vf_begin(k);
    VFState *b = vf_begin(0);
    vf_push(b, x);
    return vf_steps(a);
}

// 值为零的更新仍累积操作次数
int opaque_loops_a(int x, int k) {
    VFState *s = vf_begin(k);
    for (int i = 0; i < x; i++)
        vf_push(s, 0);
    return vf_total(s);
}

int opaque_loops_b(int x, int k) {
    VFState *s = vf_begin(k);
    for (int i = 0; i < x; i++)
        vf_push(s, 0);
    return vf_steps(s);
}
