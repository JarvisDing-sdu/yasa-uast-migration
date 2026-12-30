#include <mat.h>

int observe(int x, int k, int out[4]) {
    ncnn::Mat a(x + 1, k + 1);
    if (a.empty())
        return 1;
    out[0] = a.h;
    out[1] = a.w;
    a.fill(float(x));
    auto copy = a.clone();
    if (copy.empty())
        return 2;
    ncnn::Mat alias = a;
    alias.fill(float(k));
    out[2] = int(copy.row(0)[0]);
    out[3] = int(a.row(0)[0]);
    return 0;
}
