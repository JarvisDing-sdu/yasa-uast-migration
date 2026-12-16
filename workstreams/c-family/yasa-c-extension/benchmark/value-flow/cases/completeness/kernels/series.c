// 完整度->组合计算->数列滤波与差分

static inline int weighted3(const int *p, int a, int b, int c) {
    return a * p[0] + b * p[1] + c * p[2];
}

static inline int sum_range(const int *prefix, int begin, int end) {
    return prefix[end] - prefix[begin];
}

// 三点滤波器选择不同中心权重
int tap_filter_a(int x, int k) {
    int v[3] = {k, x, k};
    return weighted3(v, 1, 0, -1);
}

int tap_filter_b(int x, int k) {
    int v[3] = {k, x, k};
    return weighted3(v, 1, 2, 1);
}

// 一次差分保留斜率而二次差分抵消斜率
int diff_signal_a(int x, int k) {
    int v[3];
    for (int i = 0; i < 3; ++i)
        v[i] = i * x + k;
    return weighted3(v, -1, 1, 0);
}

int diff_signal_b(int x, int k) {
    int v[3];
    for (int i = 0; i < 3; ++i)
        v[i] = i * x + k;
    return weighted3(v, 1, -2, 1);
}

// 前缀和相减后只保留目标区间
int window_prefix_a(int x, int k) {
    int v[3] = {k, x, k};
    int prefix[4] = {0};
    for (int i = 0; i < 3; ++i)
        prefix[i + 1] = prefix[i] + v[i];
    return sum_range(prefix, 1, 3);
}

int window_prefix_b(int x, int k) {
    int v[3] = {k, x, k};
    int prefix[4] = {0};
    for (int i = 0; i < 3; ++i)
        prefix[i + 1] = prefix[i] + v[i];
    return sum_range(prefix, 2, 3);
}

// 步长为二的采样相位
int downsample_a(int x, int k) {
    int v[4] = {x, k, x, k}, out[2] = {0};
    for (int i = 0; i < 4; ++i)
        out[i % 2] += v[i];
    return out[1];
}

int downsample_b(int x, int k) {
    int v[4] = {x, k, x, k}, out[2] = {0};
    for (int i = 0; i < 4; ++i)
        out[i % 2] += v[i];
    return out[0];
}
