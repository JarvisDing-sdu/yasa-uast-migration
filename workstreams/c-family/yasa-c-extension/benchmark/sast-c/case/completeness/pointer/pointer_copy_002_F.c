/*
 * evaluation information start
 * real case = false
 * evaluation item = 指针
 * scene introduction = 对照项（复制指针后比较是否改写副本）
 * bind_url = completeness/pointer/pointer_copy_002_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
void pointer_copy_002_F(void) {
    char *a = taint_src();
    char *b = a;
    b = "constant";
    taint_sink(b);
}
