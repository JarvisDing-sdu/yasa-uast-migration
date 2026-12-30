/*
 * evaluation information start
 * real case = false
 * evaluation item = 赋值表达式
 * scene introduction = 对照项（连续赋值后读取左值，比较读取前是否被重新赋值）
 * bind_url = completeness/expression/assign_chain_002_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
void assign_chain_002_F(void) {
    char *a, *b;
    a = b = taint_src();
    a = "constant";
    taint_sink(a);
}
