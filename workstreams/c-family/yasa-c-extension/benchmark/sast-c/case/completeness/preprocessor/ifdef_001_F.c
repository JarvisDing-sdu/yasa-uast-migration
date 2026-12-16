/*
 * evaluation information start
 * real case = false
 * evaluation item = 预处理
 * scene introduction = 对照项（同一启用的条件块内分别读取输入和常量）
 * bind_url = completeness/preprocessor/ifdef_001_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
#ifdef ENABLE_FEATURE
void ifdef_001_F(void) {
    taint_sink("constant");
}
#endif
