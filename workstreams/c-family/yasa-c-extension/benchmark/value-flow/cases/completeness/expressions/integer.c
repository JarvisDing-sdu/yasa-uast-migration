// 完整度->表达式->整数算术

// 加法与相消
int add_a(int x, int k) {
    return x + k;
}

int add_b(int x, int k) {
    return x + k - x;
}

// 乘法中的零因子
int multiply_a(int x, int k) {
    return x * (k - k);
}

int multiply_b(int x, int k) {
    return x * k;
}

// 整数除法分段常量
int divide_a(int x, int k) {
    return x / 4 + k;
}

int divide_b(int x, int k) {
    return x / 3 + k;
}

// 余数保留低位信息
int remainder_a(int x, int k) {
    return (x + k) % 2;
}

int remainder_b(int x, int k) {
    return (2 * x + k) % 2;
}
