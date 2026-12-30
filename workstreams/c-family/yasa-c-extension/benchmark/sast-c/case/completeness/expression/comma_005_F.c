/*
 * evaluation information start
 * real case = false
 * evaluation item = 逗号表达式
 * scene introduction = 对照项（逗号表达式返回最后一个操作数，交换输入与初始值的顺序）
 * bind_url = completeness/expression/comma_005_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
void comma_005_F(void) {
    char *a = 0;
    a = (taint_src(), a);
    taint_sink(a);
}
