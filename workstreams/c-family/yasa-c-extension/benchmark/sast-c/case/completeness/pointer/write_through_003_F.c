/*
 * evaluation information start
 * real case = false
 * evaluation item = 指针别名
 * scene introduction = 对照项（经指针写入，分别指向最终读取的变量或其他变量）
 * bind_url = completeness/pointer/write_through_003_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
void write_through_003_F(void) {
    char *a = "safe";
    char *other = "constant";
    char **pp = &other;
    *pp = taint_src();
    taint_sink(a);
}
