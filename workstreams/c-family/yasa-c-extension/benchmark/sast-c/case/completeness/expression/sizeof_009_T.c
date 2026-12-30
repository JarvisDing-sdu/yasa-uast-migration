/*
 * evaluation information start
 * real case = true
 * evaluation item = 编译期常量
 * scene introduction = 对照项（比较指针值与仅依赖其类型的 sizeof 表达式）
 * bind_url = completeness/expression/sizeof_009_T
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
void sink_len(unsigned long n);
void sizeof_009_T(void) {
    char *t = taint_src();
    char buf[16];
    taint_sink((const char *)t);
}
