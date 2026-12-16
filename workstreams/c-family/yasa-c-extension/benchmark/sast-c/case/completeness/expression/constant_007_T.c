/*
 * evaluation information start
 * real case = true
 * evaluation item = 常量
 * scene introduction = 对照项（已读取输入，分别传递该变量和字符串常量）
 * bind_url = completeness/expression/constant_007_T
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
void constant_007_T(void) {
    char *t = taint_src();
    taint_sink(t);
}
