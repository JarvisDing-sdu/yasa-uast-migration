/*
 * evaluation information start
 * real case = false
 * evaluation item = 跨文件
 * scene introduction = 对照项（读取跨文件共享变量前是否重新赋值）
 * bind_url = completeness/cross_file/extern_global_004_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
char *shared_value;
void read_shared(void);
void extern_global_004_F(void) {
    shared_value = taint_src();
    shared_value = "constant";
    read_shared();
}
