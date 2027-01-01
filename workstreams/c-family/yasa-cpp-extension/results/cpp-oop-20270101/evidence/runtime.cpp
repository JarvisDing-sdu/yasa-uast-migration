#include <cstdio>
#include <cstdlib>
static char tag[] = "jade-17";
extern "C" char* mark_value() { return tag; }
extern "C" void observe_value(const char* p) { std::printf("OUT %s\n", p ? p : "(null)"); }
extern "C" int choose() {return std::getenv("TEST_CHOICE")[0] == '1';}
extern "C" void record_event(const char* tag) {std::printf("CALL %s\n",tag);}
