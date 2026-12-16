// 准确度->组合场景->环形队列

typedef struct {
    int v[3];
    unsigned head, count;
} Queue;

static inline void enqueue(Queue *q, int value) {
    q->v[(q->head + q->count) % 3] = value;
    ++q->count;
}

static inline int dequeue(Queue *q) {
    int value = q->v[q->head];
    q->head = (q->head + 1) % 3;
    --q->count;
    return value;
}

// 入队顺序与队首元素
int queue_order_a(int x, int k) {
    Queue q = {0};
    enqueue(&q, x);
    enqueue(&q, k);
    int front = dequeue(&q);
    (void)front;
    return front;
}

int queue_order_b(int x, int k) {
    Queue q = {0};
    enqueue(&q, x);
    enqueue(&q, k);
    int front = dequeue(&q);
    (void)front;
    return dequeue(&q);
}

// 写指针在数组尾部回绕
int queue_wrap_a(int x, int k) {
    Queue q = {.head = 2};
    enqueue(&q, k);
    enqueue(&q, x);
    return q.v[2];
}

int queue_wrap_b(int x, int k) {
    Queue q = {.head = 2};
    enqueue(&q, k);
    enqueue(&q, x);
    return q.v[0];
}

// 出队后复用已释放的槽位
int queue_reuse_a(int x, int k) {
    Queue q = {0};
    enqueue(&q, k);
    enqueue(&q, k);
    enqueue(&q, k);
    (void)dequeue(&q);
    enqueue(&q, x);
    return q.v[0];
}

int queue_reuse_b(int x, int k) {
    Queue q = {0};
    enqueue(&q, k);
    enqueue(&q, k);
    enqueue(&q, k);
    (void)dequeue(&q);
    enqueue(&q, x);
    return q.v[q.head];
}

// 复制队列后独立更新副本
int queue_copy_a(int x, int k) {
    Queue q = {.head = 1};
    enqueue(&q, k);
    Queue copy = q;
    (void)dequeue(&copy);
    enqueue(&copy, x);
    return dequeue(&q);
}

int queue_copy_b(int x, int k) {
    Queue q = {.head = 1};
    enqueue(&q, k);
    Queue copy = q;
    (void)dequeue(&copy);
    enqueue(&copy, x);
    return dequeue(&copy);
}
