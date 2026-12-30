/*
 * evaluation information start
 * real case = false
 * evaluation item = 结构体字段
 * scene introduction = 对照项（相同 typedef 类型，读取写入对象或独立实例的同名成员）
 * bind_url = accuracy/field_sensitive/struct/typedef_008_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
typedef struct { char *data; } Box;
void typedef_008_F(void) {
    Box b;
    b.data = taint_src();
    Box other = { "constant" };
    taint_sink(other.data);
}
