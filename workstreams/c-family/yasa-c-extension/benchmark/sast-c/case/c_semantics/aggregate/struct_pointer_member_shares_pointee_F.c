/*
 * evaluation information start
 * real case = false
 * evaluation item = 指针成员复制
 * scene introduction = 对照项（结构体复制后指针共享原缓冲区，或副本改指独立缓冲区）
 * bind_url = c_semantics/aggregate/struct_pointer_member_shares_pointee_F
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
struct S { char *p; };

void struct_pointer_member_shares_pointee_F(void) {
    char buf[64] = "safe";
    struct S a = { buf };
    struct S b = a;
    char other[64] = "constant";
    b.p = other;
    strcpy(a.p, taint_src());
    taint_sink(b.p);
}
