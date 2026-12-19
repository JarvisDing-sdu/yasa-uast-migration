struct Parent { int root; };
namespace local {
struct Parent { int nested; };
struct Explicit : ::Parent { int f(){ return root; } };
struct Near : Parent { int g(){ return nested; } };
using Global=::Parent;
struct Alias : Global { int h(){ return root; } };
}
namespace lib { struct Base { int x; }; }
namespace project {
namespace lib { struct Base { int y; }; }
struct Far : ::lib::Base { int read(){return x;} };
struct Close : lib::Base { int read(){return y;} };
}
