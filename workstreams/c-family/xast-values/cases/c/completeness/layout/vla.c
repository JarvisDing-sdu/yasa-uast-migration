// 完整度->布局与表示->多层变长数组和类型名

#include <stddef.h>

static inline void mark(int n, int p[static 2][n], int value) {
    p[1][n - 1] = value;
}

// 变长数组 typedef 捕获声明时的边界
int ce_vla_subtype_a(int x, int k) {
    int n = x + 1;
    typedef int Row[n];
    n = k + 1;
    Row r;
    (void)r;
    return n;
}

int ce_vla_subtype_b(int x, int k) {
    int n = x + 1;
    typedef int Row[n];
    n = k + 1;
    Row r;
    (void)r;
    return (int)(sizeof(Row) / sizeof(int)) + n;
}

// 指向变长行的指针和二维行距
int ce_vla_pointer_a(int x, int k) {
    int width = x + 1;
    int data[2][width];
    int (*rows)[width] = data;
    rows[0][0] = k;
    return (int)(sizeof *rows / sizeof(int)) + rows[0][0];
}

int ce_vla_pointer_b(int x, int k) {
    int width = x + 1;
    int data[2][width];
    int (*rows)[width] = data;
    rows[0][0] = k;
    return rows[0][0];
}

// 数组形参 static 约束和运行时行宽
int ce_vla_static_a(int x, int k) {
    int n = k + 2;
    int a[2][n];
    for (int r = 0; r < 2; ++r)
        for (int c = 0; c < n; ++c)
            a[r][c] = k;
    mark(n, a, x);
    return a[1][n - 1];
}

int ce_vla_static_b(int x, int k) {
    int n = k + 2;
    int a[2][n];
    for (int r = 0; r < 2; ++r)
        for (int c = 0; c < n; ++c)
            a[r][c] = k;
    mark(n, a, x);
    return a[0][n - 1];
}

// 动态维度三维数组的下标传递
int ce_vla_3d_a(int x, int k) {
    int n = k + 1;
    int a[2][n][2];
    int (*p)[n][2] = a;
    p[1][n - 1][0] = x;
    p[1][n - 1][1] = k;
    return a[1][k][0];
}

int ce_vla_3d_b(int x, int k) {
    int n = k + 1;
    int a[2][n][2];
    int (*p)[n][2] = a;
    p[1][n - 1][0] = x;
    p[1][n - 1][1] = k;
    return a[1][k][1];
}
