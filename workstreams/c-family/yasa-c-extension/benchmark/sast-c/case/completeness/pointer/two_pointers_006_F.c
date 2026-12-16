/*
 * evaluation information start
 * real case = false
 * evaluation item = 指针别名
 * scene introduction = 对照项（写指针和读指针分别指向同一变量或两个变量）
 * bind_url = completeness/pointer/two_pointers_006_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
void two_pointers_006_F(void) {
    char *data = "safe";
    char **writer = &data;
    char *other = "constant";
    char **reader = &other;
    *writer = taint_src();
    taint_sink(*reader);
}
