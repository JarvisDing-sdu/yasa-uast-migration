// 准确度->引用与别名->引用绑定和写回

// 左值引用写入原对象
int cx_alias_lvalue_a(int x, int k) {
    int a = k, b = k;
    int &slot = a;
    slot = x;
    return b + b;
}

int cx_alias_lvalue_b(int x, int k) {
    int a = k, b = k;
    int &slot = a;
    slot = x;
    return a + b;
}

// 常量引用观察后续修改
int cx_alias_const_a(int x, int k) {
    int a = k;
    const int &live = a;
    const int snap = live;
    a = x;
    return snap + snap;
}

int cx_alias_const_b(int x, int k) {
    int a = k;
    const int &live = a;
    const int snap = live;
    a = x;
    return live + snap;
}

// 右值引用延长临时量存活期
int cx_alias_rvalue_a(int x, int k) {
    int &&tmp = int(x);
    int &ref = tmp;
    [[maybe_unused]] int saved = ref;
    ref = k;
    return saved + tmp;
}

int cx_alias_rvalue_b(int x, int k) {
    int &&tmp = int(x);
    int &ref = tmp;
    [[maybe_unused]] int saved = ref;
    ref = k;
    return ref + tmp;
}

// 条件表达式保留左值类别
int cx_alias_select_a(int x, int k) {
    int a = k, b = k;
    int &dst = k ? a : b;
    dst = x;
    return k ? a : b;
}

int cx_alias_select_b(int x, int k) {
    int a = k, b = k;
    int &dst = k ? a : b;
    dst = x;
    return k ? b : a;
}
