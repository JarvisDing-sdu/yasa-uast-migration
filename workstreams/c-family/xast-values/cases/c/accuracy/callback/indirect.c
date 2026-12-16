// 准确度->回调与调用约定->间接递归和状态分派

typedef struct Machine Machine;
typedef int (*Step)(const Machine *state, int depth);

struct Machine {
    int first, second;
    Step methods[2];
};

static inline int read_a(const Machine *s, int n) {
    return n ? s->methods[1](s, n - 1) : s->first;
}

static inline int read_b(const Machine *s, int n) {
    return n ? s->methods[0](s, n - 1) : s->second;
}

static inline int pick(const Machine *s, int n) {
    return s->methods[n](s, 0);
}

// 回调互递归按剩余层数终止
int ce_machine_depth_a(int x, int k) {
    Machine m = {x, k, {read_a, read_b}};
    return m.methods[0](&m, 1);
}

int ce_machine_depth_b(int x, int k) {
    Machine m = {x, k, {read_a, read_b}};
    return m.methods[0](&m, 2);
}

// 替换回调表成员影响下次间接调用
int ce_machine_replace_a(int x, int k) {
    Machine m = {x, k, {read_a, read_b}};
    int before = pick(&m, 0);
    m.methods[0] = read_b;
    (void)before;
    return pick(&m, 0);
}

int ce_machine_replace_b(int x, int k) {
    Machine m = {x, k, {read_a, read_b}};
    int before = pick(&m, 0);
    m.methods[0] = read_b;
    (void)before;
    return before;
}

// 复制回调表后显式传入不同接收者
int ce_machine_clone_a(int x, int k) {
    Machine m = {x, k, {read_a, read_b}};
    Machine copy = m;
    copy.first = k;
    (void)copy;
    return m.methods[0](&copy, 0);
}

int ce_machine_clone_b(int x, int k) {
    Machine m = {x, k, {read_a, read_b}};
    Machine copy = m;
    copy.first = k;
    (void)copy;
    return m.methods[0](&m, 0);
}

// 只切换方法指针保持接收者不变
int ce_machine_cycle_a(int x, int k) {
    Machine m = {x, k, {read_b, read_a}};
    Step a = m.methods[0];
    Step b = m.methods[1];
    (void)a;
    (void)b;
    return b(&m, 0);
}

int ce_machine_cycle_b(int x, int k) {
    Machine m = {x, k, {read_b, read_a}};
    Step a = m.methods[0];
    Step b = m.methods[1];
    (void)a;
    (void)b;
    return a(&m, 0);
}
