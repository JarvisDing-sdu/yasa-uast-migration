/*
 * evaluation information start
 * real case = false
 * evaluation item = 指针
 * scene introduction = 对照项（解引用时指针指向输入变量或另一个局部变量）
 * bind_url = completeness/pointer/address_of_001_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
void address_of_001_F(void) {
    char *t = taint_src();
    char *other = "constant";
    char **pp = &other;
    taint_sink(*pp);
}
