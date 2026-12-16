// 准确度->组合场景->分段累计

typedef struct {
    int sum, count;
} Stats;

static inline void push(Stats *s, int value) {
    s->sum += value;
    s->count++;
}

static inline Stats merge(Stats a, Stats b) {
    return (Stats){a.sum + b.sum, a.count + b.count};
}

static inline void reset(Stats *s) {
    *s = (Stats){0};
}

// 样本均值与样本个数
int stream_mean_a(int x, int k) {
    Stats s = {0};
    push(&s, x);
    push(&s, k);
    return s.sum / s.count;
}

int stream_mean_b(int x, int k) {
    Stats s = {0};
    push(&s, x);
    push(&s, k);
    return s.count;
}

// 合并两个分片的累计状态
int stream_merge_a(int x, int k) {
    Stats a = {0}, b = {0};
    push(&a, k);
    push(&b, x);
    Stats combined = merge(a, b);
    (void)combined;
    return a.sum;
}

int stream_merge_b(int x, int k) {
    Stats a = {0}, b = {0};
    push(&a, k);
    push(&b, x);
    Stats combined = merge(a, b);
    (void)combined;
    return combined.sum;
}

// 窗口重置前后的快照
int stream_reset_a(int x, int k) {
    Stats s = {0};
    push(&s, x);
    Stats saved = s;
    reset(&s);
    push(&s, k);
    (void)saved;
    return saved.sum;
}

int stream_reset_b(int x, int k) {
    Stats s = {0};
    push(&s, x);
    Stats saved = s;
    reset(&s);
    push(&s, k);
    (void)saved;
    return s.sum;
}

// 分组聚合仅更新命中的流
int stream_mask_a(int x, int k) {
    Stats streams[2] = {{0}, {0}};
    for (int j = 0; j < 4; ++j)
        push(&streams[j % 2], j % 2 == k ? x : j);
    return streams[1 - k].sum;
}

int stream_mask_b(int x, int k) {
    Stats streams[2] = {{0}, {0}};
    for (int j = 0; j < 4; ++j)
        push(&streams[j % 2], j % 2 == k ? x : j);
    return streams[k].sum;
}
