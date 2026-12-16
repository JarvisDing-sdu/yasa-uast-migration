/*
 * evaluation information start
 * real case = false
 * evaluation item = 指针运算
 * scene introduction = 对照项（使用相同偏移，基址取输入或固定字符数组）
 * bind_url = completeness/expression/pointer_arith_006_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
void pointer_arith_006_F(void) {
    char *t = taint_src();
    taint_sink("constant" + 2);
}
