#include <zstd.h>

int observe(int x, int k, int out[4]) {
    unsigned char input[5] = {(unsigned char)x, (unsigned char)k, 0, 0, 0};
    unsigned char packed[128], plain[5] = {0};
    size_t size = (size_t)x + 2;
    input[size - 1] = (unsigned char)(k + 1);
    size_t wrote = ZSTD_compress(packed, sizeof packed, input, size, 1);
    if (ZSTD_isError(wrote))
        return 1;
    unsigned long long declared = ZSTD_getFrameContentSize(packed, wrote);
    size_t n = ZSTD_decompress(plain, sizeof plain, packed, wrote);
    if (ZSTD_isError(n) || declared != n || n != size)
        return 2;
    out[0] = (int)plain[n - 1];
    out[1] = (int)plain[0];
    out[2] = (int)declared;
    out[3] = (int)(declared == n);
    return 0;
}
