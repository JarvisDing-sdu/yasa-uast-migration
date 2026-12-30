// 准确度->求值与系统接口->字节序和小规模图像处理

#include <stdint.h>
#include <stddef.h>

typedef struct {
    unsigned char c[3];
} Pixel;

static inline void pack(uint16_t n, unsigned char out[static 2]) {
    out[0] = (unsigned char)(n >> 8);
    out[1] = (unsigned char)(n & 255u);
}

static inline unsigned unpack(const unsigned char in[static 2]) {
    return ((unsigned)in[0] << 8) | in[1];
}

static inline void paint(Pixel *data, size_t stride, int y, int n) {
    data[stride * (size_t)y].c[1] = (unsigned char)n;
}

// 整数编码到两个独立的字节槽
int ce_image_pack_a(int x, int k) {
    unsigned char buf[2];
    pack((uint16_t)((unsigned)x * 256u + (unsigned)k), buf);
    return buf[1];
}

int ce_image_pack_b(int x, int k) {
    unsigned char buf[2];
    pack((uint16_t)((unsigned)x * 256u + (unsigned)k), buf);
    return buf[0];
}

// 两个字节复原后分别投影高低位
int ce_image_unpack_a(int x, int k) {
    unsigned char in[2] = {(unsigned char)k, (unsigned char)x};
    unsigned n = unpack(in);
    return (int)(n >> 8);
}

int ce_image_unpack_b(int x, int k) {
    unsigned char in[2] = {(unsigned char)k, (unsigned char)x};
    unsigned n = unpack(in);
    return (int)(n & 255u);
}

// 行跨度回调只修改行首指定通道
int ce_image_row_a(int x, int k) {
    Pixel buf[6] = {0};
    paint(buf, 3, k, x);
    return buf[3 * k].c[2];
}

int ce_image_row_b(int x, int k) {
    Pixel buf[6] = {0};
    paint(buf, 3, k, x);
    return buf[3 * k].c[1];
}

// 结构数组每行额外的填充元素
int ce_image_stride_a(int x, int k) {
    Pixel buf[6] = {0};
    paint(buf, 3, 1, x);
    paint(buf, 3, 0, k);
    return buf[3].c[1];
}

int ce_image_stride_b(int x, int k) {
    Pixel buf[6] = {0};
    paint(buf, 3, 1, x);
    paint(buf, 3, 0, k);
    return buf[2].c[1];
}
