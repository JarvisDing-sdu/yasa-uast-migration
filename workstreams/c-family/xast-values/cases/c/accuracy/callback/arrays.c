// 准确度->回调与调用约定->指针数组与数组指针

typedef int Row[2];

static inline Row *choose(Row a[2], int index) {
    return &a[index];
}

static inline void swap_slots(int **a, int **b) {
    int *t = *a;
    *a = *b;
    *b = t;
}

static inline void bind(int **dest, int *src) {
    *dest = src;
}

// 返回行指针再按列读取
int ce_slots_select_a(int x, int k) {
    Row grid[2] = {{x, k}, {k, x}};
    Row *p = choose(grid, k);
    return (*p)[1 - k];
}

int ce_slots_select_b(int x, int k) {
    Row grid[2] = {{x, k}, {k, x}};
    Row *p = choose(grid, k);
    return (*p)[k];
}

// 交换指针数组槽位保留被指对象原值
int ce_slots_swap_a(int x, int k) {
    int *slots[] = {&x, &k};
    swap_slots(&slots[0], &slots[1]);
    return *slots[1];
}

int ce_slots_swap_b(int x, int k) {
    int *slots[] = {&x, &k};
    swap_slots(&slots[0], &slots[1]);
    return *slots[0];
}

// 多级输出参数重定向到另一局部量
int ce_slots_replace_a(int x, int k) {
    int *p = &x;
    int *saved = p;
    bind(&p, &k);
    (void)saved;
    return *saved;
}

int ce_slots_replace_b(int x, int k) {
    int *p = &x;
    int *saved = p;
    bind(&p, &k);
    (void)saved;
    return *p;
}

// 复制行内容与指向行的别名不同
int ce_slots_copy_a(int x, int k) {
    Row a[2] = {{x, k}, {0, 0}};
    Row *q = &a[0];
    a[1][0] = (*q)[0];
    a[0][0] = k;
    return (*q)[0];
}

int ce_slots_copy_b(int x, int k) {
    Row a[2] = {{x, k}, {0, 0}};
    Row *q = &a[0];
    a[1][0] = (*q)[0];
    a[0][0] = k;
    return a[1][0];
}
