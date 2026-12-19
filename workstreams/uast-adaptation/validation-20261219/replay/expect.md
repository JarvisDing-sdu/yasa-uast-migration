# 七个项目的源码抽查约定

合计十个函数。按第一次测试前阅读源码时记录的预期重建，见 [witnesses.py](witnesses.py)。同一组预期分别检查单文件和批量导出。前后差异中发现的问题另由 [compare.py](compare.py) 检查，属于修复回归样例。

| 项目 | 源码与函数 | 检查内容 |
| --- | --- | --- |
| RecastNavigation | `Recast/Source/Recast.cpp` 的 `rcSqrt` | 只调用一次 `sqrtf(x)`，直接返回该值 |
| ZXing-C++ | `core/src/BitArray.cpp` 的 `bitwiseXOR`、`toBytes` | 异或更新区分当前对象与另一个对象。向 `res[i]` 传入条件表达式的值，只在取位分支进行一次后缀自增，返回 `res` |
| GeographicLib | `src/Geodesic.cpp` 的 `DirectLine`、`ArcDirectLine` | 同一调用中布尔参数分别为假、真，距离参数为 `s12`、`a12`，顺序及返回值正确 |
| libHaru | `src/hpdf_page_operator.c` 的 `HPDF_Page_SetLineWidth` | 按顺序调用两个写入函数、更新 `attr->gstate->line_width`、返回 `ret` |
| libxlsxwriter | `src/format.c` 的 `format_set_font_size`、`format_set_font_color` | 字号赋值位于上下界检查内，颜色写入另一个字段 |
| TagLib | `taglib/tag.cpp` 的 `Tag::isEmpty` | 返回值保留五个成员调用的接收者和两次与零比较，共七个合取项 |
| Bullet | `src/BulletCollision/BroadphaseCollision/btSimpleBroadphase.cpp` 的 `testAabbOverlap` | 两次转换分别使用 `proxy0`、`proxy1`，再按顺序传入 `aabbOverlap(p0, p1)` 并返回 |
