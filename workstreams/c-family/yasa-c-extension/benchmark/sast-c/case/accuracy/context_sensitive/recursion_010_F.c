/*
 * evaluation information start
 * real case = false
 * evaluation item = 函数调用
 * scene introduction = 对照项（固定递归三层，比较递归步转发原实参和常量）
 * bind_url = accuracy/context_sensitive/recursion_010_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
static void recurse(char *x, int n) {
    if (n <= 0) {
        taint_sink(x);
        return;
    }
    recurse("constant", n - 1);
}
void recursion_010_F(void) {
    recurse(taint_src(), 3);
}
