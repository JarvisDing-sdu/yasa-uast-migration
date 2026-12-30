#include <json/json.h>

int observe(int x, int k, int out[4]) {
    Json::Value obj(Json::objectValue), list(Json::arrayValue);
    list.append(x);
    list.append(k);
    obj["v"] = list;
    out[0] = obj["v"][0].asInt();
    out[1] = obj["v"][1].asInt();
    auto copy = obj;
    copy["v"][0] = k;
    out[2] = copy["v"][0].asInt();
    out[3] = obj["v"][0].asInt();
    return 0;
}
