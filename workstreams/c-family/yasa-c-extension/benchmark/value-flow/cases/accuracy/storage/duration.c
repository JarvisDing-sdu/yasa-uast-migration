// 准确度->存储与作用域->存储期和显式复位

static int bank[2];

static inline int stored_at(int index) {
    return bank[index];
}

static inline int exchange_value(int incoming) {
    static int last;
    int old = last;
    last = incoming;
    return old;
}

static inline int total(int reset, int n) {
    static int state;
    if (reset)
        state = 0;
    state += n;
    return state;
}

static _Thread_local int local_slot;

static inline int load_thread_slot(void) {
    return local_slot;
}

// 文件内静态数组的独立槽位
int global_slot_a(int x, int k) {
    bank[0] = k;
    bank[1] = x;
    return stored_at(1);
}

int global_slot_b(int x, int k) {
    bank[0] = k;
    bank[1] = x;
    return stored_at(0);
}

// 函数内静态量读取上次写入
int static_exchange_a(int x, int k) {
    (void)exchange_value(k);
    return exchange_value(x);
}

int static_exchange_b(int x, int k) {
    (void)exchange_value(x);
    return exchange_value(k);
}

// 复位操作隔离两次累加
int static_reset_a(int x, int k) {
    (void)total(1, x);
    return total(1, k);
}

int static_reset_b(int x, int k) {
    (void)total(1, x);
    return total(0, k);
}

// 单线程内线程局部量的覆盖
int thread_local_a(int x, int k) {
    local_slot = k;
    local_slot = x;
    return load_thread_slot();
}

int thread_local_b(int x, int k) {
    local_slot = x;
    local_slot = k;
    return load_thread_slot();
}
