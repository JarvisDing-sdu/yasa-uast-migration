// 准确度->对象区分->有界链结构

typedef struct Node {
    int value;
    struct Node *next;
} Node;

// 链表头节点与后继节点
int successor_a(int x, int k) {
    Node tail = {x, 0}, head = {k, &tail};
    return head.value;
}

int successor_b(int x, int k) {
    Node tail = {x, 0}, head = {k, &tail};
    return head.next->value;
}

// 重连指针跳过中间节点
int bypass_a(int x, int k) {
    Node end = {k, 0}, middle = {x, &end}, head = {k, &middle};
    Node *saved = head.next;
    head.next = saved->next;
    return saved->value;
}

int bypass_b(int x, int k) {
    Node end = {k, 0}, middle = {x, &end}, head = {k, &middle};
    Node *saved = head.next;
    head.next = saved->next;
    return head.next->value;
}

// 两个表头共用同一尾节点
int shared_tail_a(int x, int k) {
    Node tail = {k, 0}, left = {k, &tail}, right = {k, &tail};
    left.next->value = x;
    return right.value;
}

int shared_tail_b(int x, int k) {
    Node tail = {k, 0}, left = {k, &tail}, right = {k, &tail};
    left.next->value = x;
    return right.next->value;
}

// 环形链中有界移动两次
int ring_a(int x, int k) {
    Node a = {x, 0}, b = {k, &a};
    a.next = &b;
    Node *p = a.next->next;
    return p->value;
}

int ring_b(int x, int k) {
    Node a = {x, 0}, b = {k, &a};
    a.next = &b;
    Node *p = a.next->next;
    return p->next->value;
}
