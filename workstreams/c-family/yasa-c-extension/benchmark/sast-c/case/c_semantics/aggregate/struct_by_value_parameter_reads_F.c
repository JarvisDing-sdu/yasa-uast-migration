/*
 * evaluation information start
 * real case = false
 * evaluation item = 按值传参
 * scene introduction = 对照项（按值传参后读取传入字段或局部副本改写后的字段）
 * bind_url = c_semantics/aggregate/struct_by_value_parameter_reads_F
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
struct S { char *p; };

static void use(struct S s) { s.p = "constant"; taint_sink(s.p); }
void struct_by_value_parameter_reads_F(void) {
    struct S s = { taint_src() };
    use(s);
}
