// 准确度->运算符与求值->复合表达式作为赋值位置

namespace {
inline int &one(int &a, int &b, bool choose) {
    return choose ? a : b;
}
} // namespace

// 条件表达式保留两个可选写入位置
int cx_glv_cond_a(int x, int k) {
    int a = k, b = k;
    (k ? a : b) = x;
    return k ? a : b;
}

int cx_glv_cond_b(int x, int k) {
    int a = k, b = k;
    (k ? a : b) = x;
    return k ? b : a;
}

// 逗号表达式右侧是实际写入目标
int cx_glv_comma_a(int x, int k) {
    int a = x, b = k;
    (a = k, b) = x;
    (void)a;
    (void)b;
    return b;
}

int cx_glv_comma_b(int x, int k) {
    int a = x, b = k;
    (a = k, b) = x;
    (void)a;
    (void)b;
    return a;
}

// 引用返回值经过函数调用后再次选择
int cx_glv_call_a(int x, int k) {
    int a = k, b = k;
    one(a, b, k) += x;
    return one(a, b, !k);
}

int cx_glv_call_b(int x, int k) {
    int a = k, b = k;
    one(a, b, k) += x;
    return one(a, b, k);
}

// 赋值本身的返回引用可再次参与赋值
int cx_glv_chained_a(int x, int k) {
    int v = k;
    int &r = (v = x);
    int before = r;
    (void)before;
    r = k;
    return v;
}

int cx_glv_chained_b(int x, int k) {
    int v = k;
    int &r = (v = x);
    int before = r;
    (void)before;
    r = k;
    return before;
}
