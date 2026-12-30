// 完整度->对象布局->显式对齐与字节还原

#include <stddef.h>
#include <stdint.h>
#include <string.h>

typedef struct {
    unsigned char prefix;
    _Alignas(max_align_t) int payload;
    int extra;
} Aligned;

_Static_assert(offsetof(Aligned, payload) % _Alignof(max_align_t) == 0, "payload aligned");

static inline int load_member(const Aligned *p, size_t offset) {
    int r;
    memcpy(&r, (const unsigned char *)p + offset, sizeof r);
    return r;
}

// 对齐填充后的成员使用真实偏移读取
int ce_aligned_off_a(int x, int k) {
    Aligned row = {0, x, k};
    return load_member(&row, offsetof(Aligned, payload));
}

int ce_aligned_off_b(int x, int k) {
    Aligned row = {0, x, k};
    return load_member(&row, offsetof(Aligned, extra));
}

// 结构体数组跨度包含尾部填充
int ce_aligned_array_a(int x, int k) {
    Aligned row[2] = {{0, x, k}, {0, k, x}};
    const unsigned char *bytes = (const unsigned char *)&row;
    int v;
    memcpy(&v, bytes + sizeof(Aligned) + offsetof(Aligned, extra), sizeof v);
    (void)v;
    return row[1].payload;
}

int ce_aligned_array_b(int x, int k) {
    Aligned row[2] = {{0, x, k}, {0, k, x}};
    const unsigned char *bytes = (const unsigned char *)&row;
    int v;
    memcpy(&v, bytes + sizeof(Aligned) + offsetof(Aligned, extra), sizeof v);
    (void)v;
    return v;
}

// 区分对象的值和静态类型对齐值
int ce_aligned_type_a(int x, int k) {
    Aligned obj = {0, x, k};
    return obj.extra + (int)_Alignof(Aligned);
}

int ce_aligned_type_b(int x, int k) {
    Aligned obj = {0, x, k};
    return obj.payload + (int)_Alignof(Aligned);
}

// 对齐的字符缓冲区按完整类型往返复制
int ce_aligned_round_a(int x, int k) {
    _Alignas(int) unsigned char buf[2 * sizeof(int)];
    int src[] = {x, k}, dest[2];
    memcpy(buf, src, sizeof src);
    memcpy(dest, buf, sizeof dest);
    return dest[1];
}

int ce_aligned_round_b(int x, int k) {
    _Alignas(int) unsigned char buf[2 * sizeof(int)];
    int src[] = {x, k}, dest[2];
    memcpy(buf, src, sizeof src);
    memcpy(dest, buf, sizeof dest);
    return dest[0];
}
