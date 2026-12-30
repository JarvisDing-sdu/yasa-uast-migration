// 准确度->组合场景->矩阵维度和坐标变换

#include <array>

namespace {
struct Grid {
    int rows, cols;

    constexpr int offset(int r, int c) const {
        return cols * r + c;
    }

    constexpr Grid transpose() const {
        return {cols, rows};
    }
};
} // namespace

// 转置后行列语义对换
int cx_shape_transpose_a(int x, int k) {
    Grid g{x + 1, k + 1};
    auto t = g.transpose();
    return t.rows;
}

int cx_shape_transpose_b(int x, int k) {
    Grid g{x + 1, k + 1};
    auto t = g.transpose();
    return t.cols;
}

// 行主序坐标映射使用列数
int cx_shape_offset_a(int x, int k) {
    Grid g{k + 2, x + 1};
    return g.offset(0, 0);
}

int cx_shape_offset_b(int x, int k) {
    Grid g{k + 2, x + 1};
    return g.offset(1, 0);
}

// 保持总元素数并合并两个维度
int cx_shape_reshape_a(int x, int k) {
    Grid g{x + 1, k + 1};
    Grid flat{1, g.rows * g.cols};
    return flat.rows;
}

int cx_shape_reshape_b(int x, int k) {
    Grid g{x + 1, k + 1};
    Grid flat{1, g.rows * g.cols};
    return flat.cols;
}

// 分块偏移与局部索引分离
int cx_shape_slice_a(int x, int k) {
    Grid g{2, 4};
    std::array<int, 8> m{};
    m[g.offset(k, x)] = x + 1;
    return m[g.offset(k, x)];
}

int cx_shape_slice_b(int x, int k) {
    Grid g{2, 4};
    std::array<int, 8> m{};
    m[g.offset(k, x)] = x + 1;
    return m[g.offset(1 - k, x)];
}
