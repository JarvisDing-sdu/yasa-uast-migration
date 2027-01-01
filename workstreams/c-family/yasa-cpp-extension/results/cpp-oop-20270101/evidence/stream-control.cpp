#include <sstream>
#include <string>
extern "C" { char *mark_value(void); void observe_value(const char *); }
int main(){
 char* input = mark_value();
 observe_value(input);
 observe_value("plain-control");
 std::string direct; direct.assign("clean");
 observe_value(direct.c_str());
 std::istringstream is("clean");
 observe_value(is.str().c_str());
 std::ostringstream os; os << is.rdbuf();
 std::string copy=os.str();
 observe_value(copy.c_str());
 return 0;
}
