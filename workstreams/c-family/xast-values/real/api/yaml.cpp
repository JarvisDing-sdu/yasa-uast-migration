#include <yaml-cpp/yaml.h>

int observe(int x, int k, int out[4]) {
    YAML::Node row;
    row["first"] = x;
    row["second"] = k;
    out[0] = row["second"].as<int>();
    out[1] = row["first"].as<int>();
    auto shared = row;
    auto copy = YAML::Clone(row);
    shared["first"] = k;
    out[2] = copy["first"].as<int>();
    out[3] = row["first"].as<int>();
    return 0;
}
