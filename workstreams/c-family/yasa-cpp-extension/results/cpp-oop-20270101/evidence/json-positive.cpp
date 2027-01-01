#include <json/json.h>
#include <sstream>
#include <string>
extern "C" { char *mark_value(void); void observe_value(const char *); }
int main() {
  char *marked = mark_value();
  observe_value(marked); // direct_marked
  observe_value("plain-control"); // direct_clear
  std::istringstream input(marked);
  Json::Value root;
  std::istream& returned = input >> root;
  std::string value = root["label"].asString();
  observe_value(value.c_str()); // parsed
  return (&returned == &input && !input.fail() && root["label"].isString()) ? 0 : 1;
}
