#include <catch2/catch_approx.hpp>
#include <catch2/matchers/catch_matchers_floating_point.hpp>

int observe(int x, int k, int out[4]) {
    out[0] = int(Catch::Approx(1.0) == double(x));
    out[1] = int(Catch::Approx(1.0) == double(k));
    auto near = Catch::Matchers::WithinAbs(2.0, 0.1);
    out[2] = int(near.match(double(k)));
    out[3] = int(near.match(double(x)));
    return 0;
}
