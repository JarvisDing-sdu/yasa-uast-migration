// 完整度->数值与序列->相同宽度的对象表示转换

#include <bit>
#include <cstdint>
#include <array>

namespace {
using U = std::uint32_t;
using S = std::int32_t;

struct Word {
    U part;
};

static_assert(sizeof(Word) == sizeof(U));

template <class T, class F> T bits(F f) {
#if defined(__has_builtin)
#if __has_builtin(__builtin_bit_cast)
    return __builtin_bit_cast(T, f);
#else
    return std::bit_cast<T>(f);
#endif
#else
    return std::bit_cast<T>(f);
#endif
}
} // namespace

// 非负整数在有符号与无符号表示之间转换
int cx_bits_std_a(int x, int k) {
    U a = U(x), b = U(k);
    (void)a;
    return int(std::bit_cast<S>(a) + S(b));
}

int cx_bits_std_b(int x, int k) {
    U a = U(x), b = U(k);
    (void)a;
    return int(std::bit_cast<S>(b) + S(b));
}

// 单字段记录与无填充整数表示的互换
int cx_bits_record_a(int x, int k) {
    Word a{U(x)}, b{U(k)};
    (void)a;
    return int(bits<U>(a) + b.part);
}

int cx_bits_record_b(int x, int k) {
    Word a{U(x)}, b{U(k)};
    (void)a;
    return int(bits<U>(b) + b.part);
}

// 转换为字节数组后按同一宽度还原
int cx_bits_back_a(int x, int k) {
    auto a = bits<std::array<unsigned char, 4>>(U(x));
    auto b = bits<std::array<unsigned char, 4>>(U(k));
    (void)a;
    return int(bits<U>(b));
}

int cx_bits_back_b(int x, int k) {
    auto a = bits<std::array<unsigned char, 4>>(U(x));
    auto b = bits<std::array<unsigned char, 4>>(U(k));
    (void)a;
    return int(bits<U>(a) + bits<U>(b));
}

// 视图的值复制先于原始对象覆写
int cx_bits_reset_a(int x, int k) {
    U source = U(x);
    Word saved = bits<Word>(source);
    (void)saved;
    source = U(k);
    return int(saved.part + source);
}

int cx_bits_reset_b(int x, int k) {
    U source = U(x);
    Word saved = bits<Word>(source);
    (void)saved;
    source = U(k);
    return int(bits<Word>(source).part);
}
