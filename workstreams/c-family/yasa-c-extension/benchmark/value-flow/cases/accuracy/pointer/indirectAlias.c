// 准确度->指针指向->间接寻址

// 二级指针修改指向而非原对象
int double_ptr_a(int x, int k) {
    int a = x, b = k;
    int *p = &a;
    int **slot = &p;
    *slot = &b;
    return *p;
}

int double_ptr_b(int x, int k) {
    int a = x, b = k;
    int *p = &a;
    int **slot = &p;
    *slot = &b;
    return a;
}

// 通过二级指针写入选中对象
int double_write_a(int x, int k) {
    int a = k, b = k;
    int *p = &b;
    int **slot = &p;
    **slot = x;
    return a + b;
}

int double_write_b(int x, int k) {
    int a = k, b = k;
    int *p = &b;
    int **slot = &p;
    **slot = x;
    return a;
}

// 指针数组内的槽位替换
int ptr_slot_a(int x, int k) {
    int a = x, b = k;
    int *v[2] = {&a, &a};
    int **slot = v + k;
    *slot = &b;
    return *v[k];
}

int ptr_slot_b(int x, int k) {
    int a = x, b = k;
    int *v[2] = {&a, &a};
    int **slot = v + k;
    *slot = &b;
    return *v[1 - k];
}

// 对象指针经过 void 指针往返
int void_roundtrip_a(int x, int k) {
    int a = 0, b = k;
    void *raw = &a;
    int *p = raw;
    *p = x;
    return a + b;
}

int void_roundtrip_b(int x, int k) {
    int a = 0, b = k;
    void *raw = &a;
    int *p = raw;
    *p = x;
    return b;
}
