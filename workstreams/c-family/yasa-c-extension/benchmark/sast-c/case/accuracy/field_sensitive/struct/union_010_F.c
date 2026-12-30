/*
 * evaluation information start
 * real case = false
 * evaluation item = 联合体
 * scene introduction = 对照项（联合体同类型成员共用存储，比较读取前是否重新写入）
 * bind_url = accuracy/field_sensitive/struct/union_010_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
typedef union { char *first; char *second; } Both;
void union_010_F(void) {
    Both u;
    u.first = taint_src();
    u.first = "constant";
    taint_sink(u.second);
}
