#define AS_TEXT(v) copy_text(v)
const char *copy_text(const char *p) { return p; }
const char *label(const char *name) {
    return AS_TEXT(name);
}
