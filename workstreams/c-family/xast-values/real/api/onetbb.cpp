#include <oneapi/tbb/parallel_for.h>
#include <oneapi/tbb/parallel_reduce.h>
#include <functional>

int observe(int x, int k, int out[4]) {
    namespace tbb = oneapi::tbb;
    int cells[2]{};
    tbb::parallel_for(0, 2, [&](int i) { cells[i] = (i == 0 ? x : 0) + k; });
    out[0] = cells[0];
    out[1] = cells[1];
    auto count = [](const tbb::blocked_range<int>& r, int n) {
        return n + (r.end() - r.begin());
    };
    out[2] = tbb::parallel_reduce(tbb::blocked_range<int>(0, k + 1), 0, count, std::plus<int>{});
    out[3] = tbb::parallel_reduce(tbb::blocked_range<int>(0, x + 1), 0, count, std::plus<int>{});
    return 0;
}
