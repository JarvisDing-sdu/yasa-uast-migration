// 完整度->布局与表示->offsetof 的成员设计符

#include <stddef.h>

typedef struct {
    int low, high;
} Cell;

typedef struct {
    int before;
    Cell rows[4];
    int after;
} Table;

typedef struct {
    int grid[2][3];
} Matrix;

// 数组成员两个固定下标的偏移差
int ce_offset_array_a(int x, int k) {
    size_t n = (offsetof(Table, rows[1]) - offsetof(Table, rows[0])) / sizeof(Cell);
    int a[] = {k, x};
    return a[n - 1];
}

int ce_offset_array_b(int x, int k) {
    size_t n = (offsetof(Table, rows[1]) - offsetof(Table, rows[0])) / sizeof(Cell);
    int a[] = {k, x};
    return a[n];
}

// 数组内嵌结构体字段的偏移选择
int ce_offset_nested_a(int x, int k) {
    Table t = {.rows[2].high = x, .rows[2].low = k};
    int v = offsetof(Table, rows[2].high) > offsetof(Table, rows[2].low);
    return v ? t.rows[2].low : x;
}

int ce_offset_nested_b(int x, int k) {
    Table t = {.rows[2].high = x, .rows[2].low = k};
    int v = offsetof(Table, rows[2].high) > offsetof(Table, rows[2].low);
    return v ? t.rows[2].high : k;
}

// 二维数组行内固定元素间距
int ce_offset_matrix_a(int x, int k) {
    size_t index = (offsetof(Matrix, grid[1][2]) - offsetof(Matrix, grid[1][0])) / sizeof(int);
    int r[3] = {k, k, x};
    return r[index];
}

int ce_offset_matrix_b(int x, int k) {
    size_t index = (offsetof(Matrix, grid[1][2]) - offsetof(Matrix, grid[1][0])) / sizeof(int);
    int r[3] = {k, k, x};
    return r[index - 1];
}

// 成员数组末元素和尾字段相对位置
int ce_offset_tail_a(int x, int k) {
    Table t = {.rows[3].low = x, .after = k};
    int after = offsetof(Table, after) > offsetof(Table, rows[3]);
    return after ? t.after : x;
}

int ce_offset_tail_b(int x, int k) {
    Table t = {.rows[3].low = x, .after = k};
    int after = offsetof(Table, after) > offsetof(Table, rows[3]);
    return after ? t.rows[3].low : k;
}
