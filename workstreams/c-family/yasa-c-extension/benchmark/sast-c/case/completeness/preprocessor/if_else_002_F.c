/*
 * evaluation information start
 * real case = false
 * evaluation item = 预处理
 * scene introduction = 对照项（USE_A 未定义，交换条件编译选中的赋值）
 * bind_url = completeness/preprocessor/if_else_002_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
void if_else_002_F(void) {
    char *t = taint_src();
#if !defined(USE_A)
    char *x = "safe";
#else
    char *x = t;
#endif
    taint_sink(x);
}
