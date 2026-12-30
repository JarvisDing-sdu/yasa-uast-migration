// 完整度->数值与标准库->无符号位运算

#include <bit>
#include <cstdint>
#include <array>

// popcount 与常量掩码投影
int cx_bit_pop_a(int x, int k) {
    unsigned n = unsigned(x) | (unsigned(k) << 3);
    return std::popcount(n & 8u);
}

int cx_bit_pop_b(int x, int k) {
    unsigned n = unsigned(x) | (unsigned(k) << 3);
    return std::popcount(n);
}

// 固定宽度循环移位保持位的对应
int cx_bit_rotate_a(int x, int k) {
    std::uint32_t bits = std::rotl(std::uint32_t(x), 4);
    return int(bits >> 4) + k;
}

int cx_bit_rotate_b(int x, int k) {
    std::uint32_t bits = std::rotl(std::uint32_t(x), 4);
    return int(bits & 15) + k;
}

// bit_width 处理零和正值
int cx_bit_width_a(int x, int k) {
    unsigned n = unsigned(x);
    return int(std::bit_width(n | 8u)) + k;
}

int cx_bit_width_b(int x, int k) {
    (void)k;
    unsigned n = unsigned(x);
    return int(std::bit_width(n));
}

// bit_cast 字节往返与对象大小
int cx_bit_cast_a(int x, int k) {
    using Bytes = std::array<std::byte, sizeof(std::uint32_t)>;
    auto bytes = std::bit_cast<Bytes>(std::uint32_t(x));
    return int(std::bit_cast<std::uint32_t>(bytes)) + k;
}

int cx_bit_cast_b(int x, int k) {
    using Bytes = std::array<std::byte, sizeof(std::uint32_t)>;
    auto bytes = std::bit_cast<Bytes>(std::uint32_t(x));
    return int(bytes.size()) + k;
}
