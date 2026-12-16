// 完整度->对象表示->矩阵视图与行跨度

typedef struct {
    int *base;
    int stride;
} Grid;

static inline int grid_read(Grid view, int row, int col) {
    return view.base[row * view.stride + col];
}

static inline int read_vla(int cols, int matrix[][cols], int r, int c) {
    return matrix[r][c];
}

// 二维视图的可见列和行末填充
int row_padding_a(int x, int k) {
    int a[6] = {k, k, k, k, x, k};
    Grid v = {a, 3};
    return grid_read(v, 1, 2);
}

int row_padding_b(int x, int k) {
    int a[6] = {k, k, k, k, x, k};
    Grid v = {a, 3};
    return grid_read(v, 1, 1);
}

// 形参中的可变列数参与行寻址
int vla_parameter_a(int x, int k) {
    int cols = k + 2;
    int v[2][cols];
    v[1][0] = x;
    v[0][cols - 1] = k;
    return read_vla(cols, v, 1, 0);
}

int vla_parameter_b(int x, int k) {
    int cols = k + 2;
    int v[2][cols];
    v[1][0] = x;
    v[0][cols - 1] = k;
    return read_vla(cols, v, 0, cols - 1);
}

// 子视图偏移和原有行跨度组合
int subgrid_a(int x, int k) {
    int a[8] = {k, k, k, k, k, x, k, k};
    Grid view = {a + 1, 4};
    return grid_read(view, 1, 1);
}

int subgrid_b(int x, int k) {
    int a[8] = {k, k, k, k, k, x, k, k};
    Grid view = {a + 1, 4};
    return grid_read(view, 1, 0);
}

// 转置过程中行列互换
int transpose_a(int x, int k) {
    int v[2][2] = {{k, x}, {k, k}}, out[2][2];
    for (int r = 0; r < 2; r++)
        for (int c = 0; c < 2; c++)
            out[c][r] = v[r][c];
    return out[1][0];
}

int transpose_b(int x, int k) {
    int v[2][2] = {{k, x}, {k, k}}, out[2][2];
    for (int r = 0; r < 2; r++)
        for (int c = 0; c < 2; c++)
            out[c][r] = v[r][c];
    return out[0][1];
}
