// Compile independently from the original source and compare the constants at each use.
extern void note(const char* file = __builtin_FILE(), const char* function = __builtin_FUNCTION(),
                 unsigned line = __builtin_LINE(), unsigned column = __builtin_COLUMN());
struct Tag {
  unsigned line;
  constexpr Tag(unsigned value = __builtin_LINE()): line(value) {}
};
extern void nested(Tag location = Tag());
struct Part {
  unsigned field = __builtin_LINE();
  Part();
};
#line 74 "model.cpp"
Part::Part() {}
struct Aggregate { unsigned field = __builtin_LINE(); };
#line 90 "client.cpp"
void caller() {
  note();
  nested();
  note("explicit", "chosen", 6, 17);
  Aggregate a{};
  note("agg","init",a.field,12);
}
#line 110 "second.cpp"
void second() { note(); nested(); }
#line 188 "direct.cpp"
const char* direct() { return __builtin_FUNCTION(); }
unsigned direct_line() { return __builtin_LINE(); }
static_assert(__builtin_LINE()==190);
static_assert(Tag().line==191);
