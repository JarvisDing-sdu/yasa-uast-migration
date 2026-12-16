/*
 * evaluation information start
 * real case = false
 * evaluation item = 类型转换
 * scene introduction = 对照项（经 void 指针转换后读取原变量或常量指针）
 * bind_url = completeness/expression/cast_004_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
void cast_004_F(void) {
    char *t = taint_src();
    taint_sink((const char *)(void *)"constant");
}
