// 准确度->回调与调用约定->跨函数状态和多返回值

#include "c_api.h"

typedef struct {
    vf_point point;
    int old;
} Output;

static inline Output process(vf_point point, int v) {
    Output o = {vf_swap(point), point.first};
    o.point.second = v;
    return o;
}

static inline void assign(int a, int b, int *both) {
    vf_split(a, b, both, both);
}

// 跨单元返回结构再覆盖部分成员
int ce_frame_record_a(int x, int k) {
    Output out = process((vf_point){x, k}, k);
    return out.old;
}

int ce_frame_record_b(int x, int k) {
    Output out = process((vf_point){x, k}, k);
    return out.point.second;
}

// 同一地址作为两个输出实参按写入顺序决定结果
int ce_frame_alias_a(int x, int k) {
    int u = 0, v = 0;
    assign(k, x, &u);
    assign(x, k, &v);
    (void)u;
    (void)v;
    return u;
}

int ce_frame_alias_b(int x, int k) {
    int u = 0, v = 0;
    assign(k, x, &u);
    assign(x, k, &v);
    (void)u;
    (void)v;
    return v;
}

// 交错重置和读取外部私有计数器
int ce_frame_state_a(int x, int k) {
    vf_reset_count(k);
    vf_external_count(x);
    int first = vf_read_count();
    vf_reset_count(k);
    int next = vf_read_count();
    vf_reset_count(0);
    (void)first;
    (void)next;
    return first;
}

int ce_frame_state_b(int x, int k) {
    vf_reset_count(k);
    vf_external_count(x);
    int first = vf_read_count();
    vf_reset_count(k);
    int next = vf_read_count();
    vf_reset_count(0);
    (void)first;
    (void)next;
    return next;
}

// 嵌套跨文件调用先交换再应用回调
int ce_frame_nested_a(int x, int k) {
    vf_point p = vf_swap((vf_point){x, k});
    return vf_apply(vf_select_c, p.first, p.second);
}

int ce_frame_nested_b(int x, int k) {
    vf_point p = vf_swap((vf_point){x, k});
    return vf_apply(vf_select_c, p.second, p.first);
}
