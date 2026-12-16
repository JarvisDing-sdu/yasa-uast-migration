// 完整度->组合计算->位图和游程编码

typedef struct {
    int value, length;
} Run;

static inline int runs(const int data[4], Run out[4]) {
    int n = 0;
    for (int i = 0; i < 4; ++i) {
        if (!n || out[n - 1].value != data[i])
            out[n++] = (Run){data[i], 1};
        else
            ++out[n - 1].length;
    }
    return n;
}

static inline int count_bits(unsigned value) {
    int n = 0;
    while (value) {
        n += (int)(value & 1u);
        value >>= 1;
    }
    return n;
}

// 连续相同数值影响游程数但不影响总长度
int run_count_a(int x, int k) {
    int a[4] = {k, x, x, k};
    Run out[4];
    int n = runs(a, out), total = 0;
    for (int i = 0; i < n; i++)
        total += out[i].length;
    (void)total;
    return total;
}

int run_count_b(int x, int k) {
    int a[4] = {k, x, x, k};
    Run out[4];
    int n = runs(a, out), total = 0;
    for (int i = 0; i < n; i++)
        total += out[i].length;
    (void)total;
    return n;
}

// 单一游程的数值与重复次数
int run_value_a(int x, int k) {
    int a[4] = {x, x, x, x};
    Run out[4];
    (void)runs(a, out);
    return out[0].value + k;
}

int run_value_b(int x, int k) {
    int a[4] = {x, x, x, x};
    Run out[4];
    (void)runs(a, out);
    return out[0].length + k;
}

// 两个置位请求可能指向同一位
int bitmap_diff_a(int x, int k) {
    unsigned a = 1u << x, b = 1u << k;
    return count_bits(a) + count_bits(b);
}

int bitmap_diff_b(int x, int k) {
    unsigned a = 1u << x, b = 1u << k;
    return count_bits(a | b);
}

// 跨字节打包时读取不同的四位分量
int bitmap_pack_a(int x, int k) {
    unsigned value = ((unsigned)x << 6) | ((unsigned)k << 2);
    unsigned lo = value & 255u, hi = value >> 8;
    unsigned combined = (hi << 8) | lo;
    return (int)((combined >> 6) & 15u);
}

int bitmap_pack_b(int x, int k) {
    unsigned value = ((unsigned)x << 6) | ((unsigned)k << 2);
    unsigned lo = value & 255u, hi = value >> 8;
    unsigned combined = (hi << 8) | lo;
    return (int)((combined >> 2) & 15u);
}
