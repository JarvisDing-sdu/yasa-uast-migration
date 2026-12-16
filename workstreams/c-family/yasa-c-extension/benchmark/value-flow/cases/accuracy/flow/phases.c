// 准确度->顺序敏感->状态更新阶段

typedef struct {
    int current, pending;
} State;

static inline void schedule(State *s, int value) {
    s->pending = value;
}

static inline void commit_value(State *s) {
    s->current = s->pending;
}

static inline int consume(State *s) {
    int old = s->current;
    s->current = 0;
    return old;
}

// 暂存后尚未提交的读操作
int defer_a(int x, int k) {
    State s = {k, k};
    schedule(&s, x);
    return s.current;
}

int defer_b(int x, int k) {
    State s = {k, k};
    schedule(&s, x);
    return s.pending;
}

// 提交发生在两次暂存之间或之后
int commit_phase_a(int x, int k) {
    State s = {k, k};
    schedule(&s, x);
    commit_value(&s);
    schedule(&s, k);
    return s.current;
}

int commit_phase_b(int x, int k) {
    State s = {k, k};
    schedule(&s, x);
    schedule(&s, k);
    commit_value(&s);
    return s.current;
}

// 先读取再复位的有状态接口
int consume_a(int x, int k) {
    State s = {x, k};
    int first = consume(&s);
    int next = consume(&s);
    (void)first;
    (void)next;
    return next;
}

int consume_b(int x, int k) {
    State s = {x, k};
    int first = consume(&s);
    int next = consume(&s);
    (void)first;
    (void)next;
    return first;
}

// 只提交指定对象的暂存值
int selective_commit_a(int x, int k) {
    State s[2] = {{k, k}, {k, k}};
    schedule(&s[0], x);
    schedule(&s[1], x);
    commit_value(&s[k]);
    return s[k].current;
}

int selective_commit_b(int x, int k) {
    State s[2] = {{k, k}, {k, k}};
    schedule(&s[0], x);
    schedule(&s[1], x);
    commit_value(&s[k]);
    return s[1 - k].current;
}
