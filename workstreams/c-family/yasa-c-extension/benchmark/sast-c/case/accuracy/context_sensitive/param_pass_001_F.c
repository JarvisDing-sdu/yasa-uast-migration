/*
 * evaluation information start
 * real case = false
 * evaluation item = 函数调用
 * scene introduction = 对照项（形参直接读取，或先在函数内重新赋值）
 * bind_url = accuracy/context_sensitive/param_pass_001_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
static void consume(char *x) {
    x = "constant"; taint_sink(x);
}
void param_pass_001_F(void) {
    consume(taint_src());
}
