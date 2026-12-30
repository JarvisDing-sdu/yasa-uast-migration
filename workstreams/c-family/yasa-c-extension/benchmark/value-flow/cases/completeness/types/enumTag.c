// 完整度->类型系统->枚举与带标签的记录

typedef enum { MODE_IDLE, MODE_WRITE = 2, MODE_READ } Mode;

typedef struct {
    Mode mode;

    union {
        int quantity;
        double ratio;
    } as;
} Sample;

static inline int evaluate(Sample value) {
    switch (value.mode) {
    case MODE_WRITE:
        return value.as.quantity;
    case MODE_READ:
        return (int)value.as.ratio;
    default:
        return 0;
    }
}

// 枚举的指定值和后继值用作下标
int enum_index_a(int x, int k) {
    int table[4] = {[MODE_WRITE] = k, [MODE_READ] = x};
    return table[MODE_WRITE];
}

int enum_index_b(int x, int k) {
    int table[4] = {[MODE_WRITE] = k, [MODE_READ] = x};
    return table[MODE_READ];
}

// 依据标签选择对应的活动成员
int tagged_record_a(int x, int k) {
    Sample s[] = {{.mode = MODE_READ, .as.ratio = x}, {.mode = MODE_WRITE, .as.quantity = k}};
    return evaluate(s[0]);
}

int tagged_record_b(int x, int k) {
    Sample s[] = {{.mode = MODE_READ, .as.ratio = x}, {.mode = MODE_WRITE, .as.quantity = k}};
    return evaluate(s[1]);
}

// 枚举常量与值的分类边界
int enum_mode_a(int x, int k) {
    Mode mode = (x == k) ? MODE_WRITE : MODE_READ;
    return mode != MODE_IDLE;
}

int enum_mode_b(int x, int k) {
    Mode mode = (x == k) ? MODE_WRITE : MODE_READ;
    return mode == MODE_READ;
}

// 记录同时切换枚举标签与联合体成员
int mode_change_a(int x, int k) {
    Sample s = {.mode = MODE_WRITE, .as.quantity = x};
    Sample old = s;
    s.mode = MODE_READ;
    s.as.ratio = k;
    (void)old;
    (void)s;
    return evaluate(old);
}

int mode_change_b(int x, int k) {
    Sample s = {.mode = MODE_WRITE, .as.quantity = x};
    Sample old = s;
    s.mode = MODE_READ;
    s.as.ratio = k;
    (void)old;
    (void)s;
    return evaluate(s);
}
