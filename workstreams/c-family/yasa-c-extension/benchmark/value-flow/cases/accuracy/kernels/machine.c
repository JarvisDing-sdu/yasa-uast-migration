// 准确度->组合场景->有限状态机

enum Phase { WAITING, READY, DONE };

typedef struct {
    enum Phase phase;
    int last;
} Machine;

static inline void tick(Machine *m, int event, int value) {
    switch (m->phase) {
    case WAITING:
        if (event)
            m->phase = READY;
        break;
    case READY:
        m->last = value;
        m->phase = DONE;
        break;
    case DONE:
        if (event)
            m->phase = WAITING;
        break;
    }
}

// 未完成状态转换时忽略载荷
int fsm_transition_a(int x, int k) {
    Machine m = {WAITING, k};
    tick(&m, 1, x);
    return m.last;
}

int fsm_transition_b(int x, int k) {
    Machine m = {WAITING, k};
    tick(&m, 1, k);
    tick(&m, 0, x);
    return m.last;
}

// 状态编号与记录的载荷分离
int fsm_payload_a(int x, int k) {
    Machine m = {READY, k};
    tick(&m, k, x);
    return m.last;
}

int fsm_payload_b(int x, int k) {
    Machine m = {READY, k};
    tick(&m, k, x);
    return m.phase;
}

// 完成后重新进入接收状态需要两个事件
int fsm_reopen_a(int x, int k) {
    Machine m = {DONE, k};
    tick(&m, 1, 0);
    tick(&m, 1, 0);
    tick(&m, 0, x);
    return m.last;
}

int fsm_reopen_b(int x, int k) {
    Machine m = {DONE, k};
    tick(&m, 1, 0);
    tick(&m, 0, x);
    return m.last;
}

// 两台相同状态机的状态相互隔离
int fsm_array_a(int x, int k) {
    Machine m[2] = {{READY, 0}, {READY, 0}};
    tick(&m[k], 1, x);
    tick(&m[1 - k], 1, k);
    return m[1 - k].last;
}

int fsm_array_b(int x, int k) {
    Machine m[2] = {{READY, 0}, {READY, 0}};
    tick(&m[k], 1, x);
    tick(&m[1 - k], 1, k);
    return m[k].last;
}
