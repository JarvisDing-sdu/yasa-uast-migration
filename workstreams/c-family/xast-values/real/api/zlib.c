#include <zlib.h>

int observe(int x, int k, int out[4]) {
    Bytef original[3] = {(Bytef)x, (Bytef)k, 7}, compressed[80], decoded[3];
    uLongf size = sizeof compressed, n = sizeof decoded;
    if (compress2(compressed, &size, original, sizeof original, 1) != Z_OK)
        return 1;
    if (uncompress(decoded, &n, compressed, size) != Z_OK || n != 3)
        return 2;
    out[0] = decoded[0];
    out[1] = decoded[1];
    out[2] = (int)n;
    out[3] = (int)(adler32(1, decoded, (uInt)n) & 65535u);
    return 0;
}
