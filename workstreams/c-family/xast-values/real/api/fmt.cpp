#include <fmt/format.h>

int observe(int x, int k, int out[4]) {
    auto digits = fmt::format("{:02}{}", x, k);
    if (digits.size() != 3)
        return 1;
    out[0] = digits[1] - '0';
    out[1] = digits[2] - '0';
    auto field = fmt::format("{:>{}}", k, x + 1);
    out[2] = field.back() - '0';
    out[3] = int(field.size());
    return 0;
}
