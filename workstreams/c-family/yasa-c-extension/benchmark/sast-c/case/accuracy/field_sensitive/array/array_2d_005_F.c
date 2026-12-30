/*
 * evaluation information start
 * real case = false
 * evaluation item = 数组
 * scene introduction = 对照项（二维数组列号相同，分别读取写入行和独立赋值的另一行）
 * bind_url = accuracy/field_sensitive/array/array_2d_005_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
void array_2d_005_F(void) {
    char *grid[2][2];
    grid[1][0] = taint_src();
    grid[0][0] = "constant";
    taint_sink(grid[0][0]);
}
