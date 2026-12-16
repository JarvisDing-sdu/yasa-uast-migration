/*
 * evaluation information start
 * real case = false
 * evaluation item = 条件表达式
 * scene introduction = 对照项（三目表达式有一支可选输入，或两支都返回常量）
 * bind_url = completeness/expression/conditional_003_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
void conditional_003_F(int n) {
    char *t = taint_src();
    char *a = n ? "constant" : "safe";
    taint_sink(a);
}
