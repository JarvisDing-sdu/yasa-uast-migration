/*
 * evaluation information start
 * real case = false
 * evaluation item = 多级指针
 * scene introduction = 对照项（三次解引用写入，修改指针链的最后一个目标）
 * bind_url = c_semantics/pointer/triple_indirection_F
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
void triple_indirection_F(void) {
    char *p = "safe";
    char *other = "constant";
    char **q = &other;
    char ***r = &q;
    char ****s = &r;
    ***s = taint_src();
    taint_sink(p);
}
