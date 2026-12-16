#include <absl/strings/str_cat.h>
#include <absl/strings/numbers.h>
#include <absl/strings/str_split.h>
#include <vector>

int observe(int x, int k, int out[4]) {
    auto s = absl::StrCat(x, ":", k);
    std::vector<std::string> v = absl::StrSplit(s, ':');
    if (v.size() != 2 || !absl::SimpleAtoi(v[0], out) || !absl::SimpleAtoi(v[1], out + 1))
        return 1;
    std::string digits = absl::StrCat(k, x);
    out[2] = int(digits.size());
    if (!absl::SimpleAtoi(digits, out + 3))
        return 2;
    return 0;
}
