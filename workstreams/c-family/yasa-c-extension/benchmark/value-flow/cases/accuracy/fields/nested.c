// 准确度->字段区分->嵌套对象

typedef struct {
    int left, right;
} Pair;

typedef struct {
    Pair head;
    Pair body[2];
} Record;

// 外层成员不同但内层字段同名
int nested_fields_a(int x, int k) {
    Record r = {.head.left = x, .body[0].left = k};
    return r.head.left;
}

int nested_fields_b(int x, int k) {
    Record r = {.head.left = x, .body[0].left = k};
    return r.body[0].left;
}

// 结构体数组的同名字段
int array_of_records_a(int x, int k) {
    Pair p[2] = {{k, k}, {k, k}};
    p[k].left = x;
    return p[1 - k].left;
}

int array_of_records_b(int x, int k) {
    Pair p[2] = {{k, k}, {k, k}};
    p[k].left = x;
    return p[k].left;
}

// 数组内嵌记录的局部覆盖
int deep_record_a(int x, int k) {
    Record r = {.body = {{x, k}, {x, k}}};
    Pair *q = &r.body[k];
    q->left = k;
    return r.body[1 - k].left;
}

int deep_record_b(int x, int k) {
    Record r = {.body = {{x, k}, {x, k}}};
    Pair *q = &r.body[k];
    q->left = k;
    return r.body[k].left;
}

// 二维数组的行列选择
int matrix_a(int x, int k) {
    int v[2][2] = {{k, k}, {k, k}};
    v[k][1 - k] = x;
    return v[1 - k][k];
}

int matrix_b(int x, int k) {
    int v[2][2] = {{k, k}, {k, k}};
    v[k][1 - k] = x;
    return v[k][1 - k];
}
