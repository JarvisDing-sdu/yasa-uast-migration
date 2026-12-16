// 完整度->类型系统->数组大小与对象布局

#include <stddef.h>

struct Layout {
    int a;
    unsigned char b;
    int c;
};

// 固定数组成员值与数组长度
int length_fixed_a(int x, int k) {
    int a[3] = {k, x, k};
    return (int)(sizeof a / sizeof a[0]);
}

int length_fixed_b(int x, int k) {
    int a[3] = {k, x, k};
    return a[1];
}

// 变长数组的运行时长度
int vla_length_a(int x, int k) {
    int n = x + 1;
    int a[n];
    a[0] = k;
    return (int)(sizeof a / sizeof a[0]);
}

int vla_length_b(int x, int k) {
    int n = x + 1;
    int a[n];
    a[0] = k;
    return a[0];
}

// 变长数组长度在声明时确定
int vla_snapshot_a(int x, int k) {
    int n = x + 1;
    int v[n];
    n = k + 1;
    v[0] = n;
    return (int)(sizeof v / sizeof *v);
}

int vla_snapshot_b(int x, int k) {
    int n = x + 1;
    int v[n];
    n = k + 1;
    v[0] = n;
    return v[0];
}

// 成员偏移与成员值分离
int member_offset_a(int x, int k) {
    struct Layout v = {k, 0, x};
    (void)v;
    return offsetof(struct Layout, c) > offsetof(struct Layout, a);
}

int member_offset_b(int x, int k) {
    struct Layout v = {k, 0, x};
    (void)v;
    return v.c;
}
