// 准确度->指针指向->直接别名

// 指针别名写回
int alias_a(int x, int k) {
    int a = k;
    int *p = &a, *q = p;
    *q = x;
    return *p;
}

int alias_b(int x, int k) {
    int a = k, b = k;
    int *p = &a, *q = &b;
    *q = x;
    return *p;
}

// 写回之前重绑定指针
int redirect_a(int x, int k) {
    int a = k, b = 0;
    int *p = &a;
    int *saved = p;
    (void)saved;
    p = &b;
    *p = x;
    return *saved;
}

int redirect_b(int x, int k) {
    int a = k, b = 0;
    int *p = &a;
    int *saved = p;
    (void)saved;
    p = &b;
    *p = x;
    return b;
}

// 条件选择目标后读取同一对象或另一对象
int conditional_ptr_a(int x, int k) {
    int a = k, b = k;
    int *p = k ? &a : &b;
    *p = x;
    return k ? a : b;
}

int conditional_ptr_b(int x, int k) {
    int a = k, b = k;
    int *p = k ? &a : &b;
    *p = x;
    return k ? b : a;
}

// 比较指针身份后选择读取分支
int pointer_equal_a(int x, int k) {
    int a = x, b = k;
    int *p = k ? &a : &b;
    return p == &a ? b : *p;
}

int pointer_equal_b(int x, int k) {
    int a = x, b = k;
    int *p = k ? &a : &b;
    return p == &a ? *p : b;
}
