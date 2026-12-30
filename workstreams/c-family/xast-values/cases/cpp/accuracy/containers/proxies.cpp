// 准确度->容器与迭代器->位代理和布尔容器

#include <vector>
#include <bitset>

// vector<bool> 的 auto 保留代理语义
int cx_proxy_vector_a(int x, int k) {
    std::vector<bool> b(2, false);
    auto ref = b[0];
    [[maybe_unused]] bool snap = b[0];
    ref = (x > k);
    return snap;
}

int cx_proxy_vector_b(int x, int k) {
    std::vector<bool> b(2, false);
    auto ref = b[0];
    [[maybe_unused]] bool snap = b[0];
    ref = (x > k);
    return b[0];
}

// 按位翻转一个代理对象
int cx_proxy_flip_a(int x, int k) {
    std::vector<bool> b{bool(x & 1), bool(k)};
    b[0].flip();
    return b[0];
}

int cx_proxy_flip_b(int x, int k) {
    std::vector<bool> b{bool(x & 1), bool(k)};
    b[0].flip();
    return b[1];
}

// bitset 的引用对象和布尔值拷贝
int cx_proxy_bits_a(int x, int k) {
    std::bitset<4> bits(x);
    auto r = bits[0];
    [[maybe_unused]] bool old = r;
    bits.set(0, k);
    return old;
}

int cx_proxy_bits_b(int x, int k) {
    std::bitset<4> bits(x);
    auto r = bits[0];
    [[maybe_unused]] bool old = r;
    bits.set(0, k);
    return bool(r);
}

// 位掩码和 count 的组合
int cx_proxy_mask_a(int x, int k) {
    std::bitset<4> b(x);
    b.set(3, k);
    return int((b & std::bitset<4>(12)).count());
}

int cx_proxy_mask_b(int x, int k) {
    std::bitset<4> b(x);
    b.set(3, k);
    return int((b & std::bitset<4>(3)).count());
}
