// 完整度->类型系统->不求值语境和泛型选择

#define VF_TYPED(value, a, b) _Generic((value), int: (a), default: (b))
typedef int Count;
#define VF_POINTER(value, a, b) _Generic((value), const int *: (a), default: (b))

// sizeof 与表达式求值
int unevaluated_a(int x, int k) {
    int y = k;
    y += (int)sizeof(x);
    return y;
}

int unevaluated_b(int x, int k) {
    int y = k;
    y += x;
    return y;
}

// 泛型选择按类型而非数值分派
int generic_type_a(int x, int k) {
    return VF_TYPED(x, x, k);
}

int generic_type_b(int x, int k) {
    return VF_TYPED((double)x, x, k);
}

// typedef 与原始类型兼容
int generic_alias_a(int x, int k) {
    Count n = x;
    return VF_TYPED(n, k, n);
}

int generic_alias_b(int x, int k) {
    Count n = x;
    return VF_TYPED(n, n, k);
}

// 指向常量的指针参与泛型分派
int generic_qualifier_a(int x, int k) {
    const int *p = &x;
    return VF_POINTER(p, *p, k);
}

int generic_qualifier_b(int x, int k) {
    const int *p = &x;
    return VF_POINTER(p, k, *p);
}
