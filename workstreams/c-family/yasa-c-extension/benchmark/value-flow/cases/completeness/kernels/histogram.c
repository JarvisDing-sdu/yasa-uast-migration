// 完整度->组合计算->直方图和前缀计数

typedef struct {
    int bin[4];
} Histogram;

static inline void increment(Histogram *h, int index) {
    ++h->bin[index];
}

static inline int count_until(const Histogram *h, int pos) {
    int n = 0;
    for (int i = 0; i <= pos; i++)
        n += h->bin[i];
    return n;
}

static inline void accumulate(Histogram *dst, const Histogram *src) {
    for (int i = 0; i < 4; ++i)
        dst->bin[i] += src->bin[i];
}

static inline int mode_index(const Histogram *h) {
    int mode = 0;
    for (int i = 1; i < 4; ++i)
        if (h->bin[i] > h->bin[mode])
            mode = i;
    return mode;
}

// 累计到指定分界位置与全部样本数
int hist_prefix_a(int x, int k) {
    Histogram h = {{0}};
    increment(&h, x);
    increment(&h, k);
    return count_until(&h, 1);
}

int hist_prefix_b(int x, int k) {
    Histogram h = {{0}};
    increment(&h, x);
    increment(&h, k);
    return count_until(&h, 3);
}

// 合并两个直方图保留源分片
int hist_merge_a(int x, int k) {
    Histogram a = {{0}}, b = {{0}};
    increment(&a, x);
    increment(&b, k);
    accumulate(&a, &b);
    return b.bin[0];
}

int hist_merge_b(int x, int k) {
    Histogram a = {{0}}, b = {{0}};
    increment(&a, x);
    increment(&b, k);
    accumulate(&a, &b);
    return a.bin[0];
}

// 最大频次位置与重复样本数
int hist_mode_a(int x, int k) {
    Histogram h = {{0}};
    increment(&h, x);
    increment(&h, x);
    int mode = mode_index(&h);
    return mode + k;
}

int hist_mode_b(int x, int k) {
    Histogram h = {{0}};
    increment(&h, x);
    increment(&h, x);
    int mode = mode_index(&h);
    return h.bin[mode] + k;
}

// 重排桶后聚合全部或部分样本
int hist_rotate_a(int x, int k) {
    Histogram h = {{0}}, out = {{0}};
    increment(&h, x);
    for (int i = 0; i < 4; ++i)
        out.bin[(i + k) % 4] = h.bin[i];
    return count_until(&out, 3);
}

int hist_rotate_b(int x, int k) {
    Histogram h = {{0}}, out = {{0}};
    increment(&h, x);
    for (int i = 0; i < 4; ++i)
        out.bin[(i + k) % 4] = h.bin[i];
    return out.bin[k];
}
