/*
 * evaluation information start
 * real case = true
 * evaluation item = 路径敏感
 * scene introduction = 对照项（读取点位于 return 之前或之后）
 * bind_url = accuracy/flow_sensitive/after_return_010_T
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
void after_return_010_T(void) {
    char *t = taint_src();
    taint_sink(t);
    return;
}
