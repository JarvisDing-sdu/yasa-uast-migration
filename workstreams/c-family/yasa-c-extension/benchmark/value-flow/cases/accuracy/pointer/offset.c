// 准确度->指针指向->合法对象内偏移

// 指针偏移与负下标
int offset_a(int x, int k) {
    int a[] = {k, x, k};
    int *p = a + 1;
    return *p;
}

int offset_b(int x, int k) {
    int a[] = {k, x, k};
    int *p = a + 1;
    return p[-1];
}

// 尾后指针退回有效元素
int end_cursor_a(int x, int k) {
    int v[] = {k, x, k};
    int *end = v + 3;
    return *(end - 1);
}

int end_cursor_b(int x, int k) {
    int v[] = {k, x, k};
    int *end = v + 3;
    return *(end - 2);
}

// 行指针按整行移动
int ptr_stride_a(int x, int k) {
    int matrix[2][2] = {{k, k}, {x, k}};
    int (*row)[2] = matrix;
    ++row;
    return (*row)[0];
}

int ptr_stride_b(int x, int k) {
    int matrix[2][2] = {{k, k}, {x, k}};
    int (*row)[2] = matrix;
    ++row;
    return (*row)[1];
}

// 同一数组内指针相减得到下标
int index_distance_a(int x, int k) {
    int v[] = {k, k, x};
    int *p = &v[2], *q = &v[0];
    return v[p - q - 1];
}

int index_distance_b(int x, int k) {
    int v[] = {k, k, x};
    int *p = &v[2], *q = &v[0];
    return v[p - q];
}
