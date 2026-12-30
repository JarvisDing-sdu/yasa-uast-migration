// 准确度->字段区分->值复制和共享对象

typedef struct {
    int left, right;
} Pair;

typedef struct {
    int value;
    int *ref;
} Box;

// 结构体按值复制后修改原对象
int copy_a(int x, int k) {
    Pair p = {x, k}, q = p;
    p.left = k;
    return q.left;
}

int copy_b(int x, int k) {
    Pair p = {x, k}, q = p;
    p.left = k;
    return p.left + q.right;
}

// 浅拷贝共享指针但不共享普通字段
int shallow_a(int x, int k) {
    int n = k;
    Box first = {k, &n}, second = first;
    first.value = x;
    *first.ref = x;
    return second.value;
}

int shallow_b(int x, int k) {
    int n = k;
    Box first = {k, &n}, second = first;
    first.value = x;
    *first.ref = x;
    return *second.ref;
}

// 结构体内嵌数组按值复制
int array_copy_a(int x, int k) {
    struct Data {
        int a[2];
    } original = {{k, x}};
    struct Data duplicate = original;
    (void)duplicate;
    original.a[1] = k;
    return duplicate.a[1];
}

int array_copy_b(int x, int k) {
    struct Data {
        int a[2];
    } original = {{k, x}};
    struct Data duplicate = original;
    (void)duplicate;
    original.a[1] = k;
    return original.a[1];
}

// 整结构体赋值使旧字段失效
int whole_record_a(int x, int k) {
    Pair p = {x, k};
    Pair snapshot = p;
    (void)snapshot;
    p = (Pair){k, k};
    return p.left;
}

int whole_record_b(int x, int k) {
    Pair p = {x, k};
    Pair snapshot = p;
    (void)snapshot;
    p = (Pair){k, k};
    return snapshot.left;
}
