// 完整度->预处理->宏与 C 表达式边界

#define VF_LOW(n) ((n) & 1)
#define VF_BARE(n) n & 1
#define VF_HALF(n) ((n) / 2)
#define VF_LITERAL(n) #n
#define VF_EXPAND_TEXT(n) VF_LITERAL(n)
#define VF_DIGIT 12

#define VF_APPLY(n) ((n)(x, k))

static inline int local_sum(int a, int b) {
    return a + b;
}

static inline int local_rhs(int a, int b) {
    (void)a;
    return b;
}

// 宏外运算符与展开结果结合
int macro_precedence_a(int x, int k) {
    return VF_LOW(x) * 2 + k;
}

int macro_precedence_b(int x, int k) {
    return (VF_BARE(x) * 4) + k;
}

// 整除宏的实参在相加前或相加后展开
int macro_argument_a(int x, int k) {
    return VF_HALF(VF_HALF(x)) + k;
}

int macro_argument_b(int x, int k) {
    return VF_HALF(x) + k;
}

// 间接字符串化后比较字面量长度
int macro_text_a(int x, int k) {
    return sizeof(VF_EXPAND_TEXT(VF_DIGIT)) == 3 ? x : k;
}

int macro_text_b(int x, int k) {
    return sizeof(VF_LITERAL(VF_DIGIT)) == 3 ? x : k;
}

// 宏展开生成不同的函数调用
int macro_function_a(int x, int k) {
    (void)x;
    (void)k;
    return VF_APPLY(local_rhs);
}

int macro_function_b(int x, int k) {
    (void)x;
    (void)k;
    return VF_APPLY(local_sum);
}
