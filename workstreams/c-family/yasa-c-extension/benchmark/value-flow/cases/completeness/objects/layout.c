// 完整度->对象表示->对象与字节序列

#include <string.h>
#include <stddef.h>

struct Pixel {
    unsigned char a, b;
};

struct Tile {
    struct Pixel p[2];
};

// 字符指针读取首成员的对象表示
int object_bytes_a(int x, int k) {
    struct Pixel p = {(unsigned char)x, (unsigned char)k};
    const unsigned char *raw = (const unsigned char *)&p;
    return raw[0];
}

int object_bytes_b(int x, int k) {
    struct Pixel p = {(unsigned char)x, (unsigned char)k};
    const unsigned char *raw = (const unsigned char *)&p;
    return raw[offsetof(struct Pixel, b)];
}

// 整型往返字节数组且不假定字节序
int byte_roundtrip_a(int x, int k) {
    unsigned char bytes[sizeof(int)];
    memcpy(bytes, &x, sizeof x);
    int y = k;
    memcpy(&y, bytes, sizeof y);
    (void)y;
    return k;
}

int byte_roundtrip_b(int x, int k) {
    unsigned char bytes[sizeof(int)];
    memcpy(bytes, &x, sizeof x);
    int y = k;
    memcpy(&y, bytes, sizeof y);
    (void)y;
    return y;
}

// 聚合对象按字节复制后改写原对象
int tile_copy_a(int x, int k) {
    struct Tile t = {.p = {{0, 0}, {0, 0}}}, copy;
    t.p[k].b = (unsigned char)x;
    memcpy(&copy, &t, sizeof t);
    t.p[k].b = 0;
    return t.p[k].b;
}

int tile_copy_b(int x, int k) {
    struct Tile t = {.p = {{0, 0}, {0, 0}}}, copy;
    t.p[k].b = (unsigned char)x;
    memcpy(&copy, &t, sizeof t);
    t.p[k].b = 0;
    return copy.p[k].b;
}

// 显式对齐不改变数组元素
int aligned_a(int x, int k) {
    _Alignas(max_align_t) unsigned char v[2] = {0, 0};
    v[k] = (unsigned char)x;
    return v[k];
}

int aligned_b(int x, int k) {
    _Alignas(max_align_t) unsigned char v[2] = {0, 0};
    v[k] = (unsigned char)x;
    return v[1 - k];
}
