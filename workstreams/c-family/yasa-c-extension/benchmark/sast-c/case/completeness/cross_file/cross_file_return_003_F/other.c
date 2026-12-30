char *taint_src(void);
void taint_sink(const char *s);
char *fetch_other(void) {
    char *input = taint_src();
    (void)input;
    return "constant";
}
