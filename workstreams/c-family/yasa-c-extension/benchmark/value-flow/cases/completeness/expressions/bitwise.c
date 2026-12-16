// 完整度->表达式->位操作

// 掩码选择输入域内外的位
int mask_a(int x, int k) {
    return (x & 4) + k;
}

int mask_b(int x, int k) {
    return (x & 2) + k;
}

// 按位或合并的两个字段
int pack_a(int x, int k) {
    return ((x << 2) | k) >> 2;
}

int pack_b(int x, int k) {
    return ((x << 2) | k) & 3;
}

// 异或可逆与重复操作抵消
int xor_a(int x, int k) {
    return (x ^ k) ^ x;
}

int xor_b(int x, int k) {
    return (x ^ k) ^ k;
}

// 无符号四位循环移位
int rotate_bits_a(int x, int k) {
    return (int)((((unsigned)x << 3) | ((unsigned)x >> 1)) & 15u) + k;
}

int rotate_bits_b(int x, int k) {
    return (int)((((unsigned)x << 3) | ((unsigned)x >> 1)) & 6u) + k;
}
